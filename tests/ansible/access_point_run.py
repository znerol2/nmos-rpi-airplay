"""Fakes and helpers of the access-point role tests: a Run of ansible with a fake nmcli, iw and
systemctl that record their calls, and the keyfile reader. GLib's KeyFile, which NetworkManager's
keyfile reader is built on, reads the profile back."""

import json
import os
import re
import shutil
import subprocess

import gi
import pytest

from helpers import REPO

gi.require_version("GLib", "2.0")
from gi.repository import GLib

ROLES = os.path.join(REPO, "ansible/roles")
KEYFILE = "/etc/NetworkManager/system-connections/aes67-ap.nmconnection"
CAPTIVE = "/etc/NetworkManager/dnsmasq-shared.d/aes67-captive.conf"
NAME = "/etc/NetworkManager/dnsmasq-shared.d/aes67-name.conf"
REGDOM = "/etc/modprobe.d/aes67-regdom.conf"
FIREWALL = "/etc/aes67-gateway/firewall.nft"
NM_STATE = "/var/lib/NetworkManager/NetworkManager.state"
NFTABLES_LINK = "/etc/systemd/system/multi-user.target.wants/nftables.service"
LEFTOVERS = [
    "/etc/NetworkManager",
    REGDOM,
    "/etc/polkit-1/rules.d/50-aes67-setup.rules",
    "/var/lib/NetworkManager",
    NFTABLES_LINK,
]
FAKE = '#!/bin/sh\necho "{name} $*" >>{log}\n{body}'
# The apply's play: it reads the page's file as the apply does, and flushes the handlers.
APPLY_PLAY = """
- hosts: all
  gather_facts: false
  vars: {gateway_name: rpi4-airplay-b2c3d4}
  tasks:
FACTS
    - ansible.builtin.import_role: {name: access-point, tasks_from: apply}
    - ansible.builtin.meta: flush_handlers
"""
# The apply's page fact: the settings file, or {} when the gateway is not set up.
READ_PAGE = """    - ansible.builtin.slurp: {src: PAGE}
      register: page_file
    - ansible.builtin.set_fact: {page: "{{ page_file.content | b64decode | from_json }}"}"""
UNSET_PAGE = "    - ansible.builtin.set_fact: {page: {}}"
UP = "nmcli --wait 20 connection up aes67-ap"
IMAGE_PLAY = """
- hosts: all
  gather_facts: false
  roles: [access-point]
"""


class Run:
    """Ansible runs of the role in one test, with the fakes on the path."""

    def __init__(self, base):
        self.base = base
        self.bin = os.path.join(base, "bin")
        self.log = os.path.join(base, "calls.log")
        os.makedirs(self.bin)
        open(self.log, "w").close()
        fakes = {
            # NMCLI_UP_FAILS makes the first few "connection up" calls fail, as a radio that was
            # just switched on does.
            "nmcli": 'count=$(dirname "$0")/up-count; n=$(cat "$count" 2>/dev/null || echo 0)\n'
            'case " $* " in *" up "*) echo $((n + 1)) >"$count"; up=1;; esac\n'
            '[ -n "$up" ] && [ "$n" -lt "${NMCLI_UP_FAILS:-0}" ] && exit 4\n'
            'exit "${NMCLI_EXIT:-0}"\n',
            "iw": "",
            "systemctl": 'case $1 in reload-or-restart) ;; *) exec /usr/local/sbin/systemctl "$@";;'
            " esac\n",
        }
        for name, body in fakes.items():
            path = os.path.join(self.bin, name)
            with open(path, "w") as f:
                f.write(FAKE.format(name=name, log=self.log, body=body))
            os.chmod(path, 0o755)
        self.page = os.path.join(base, "settings.json")

    def calls(self):
        with open(self.log) as f:
            return f.read().splitlines()

    def play(self, text, **extra):
        path = os.path.join(self.base, "play.yml")
        with open(path, "w") as f:
            f.write(text.replace("PAGE", self.page))
        # The test container's packages stand in for the role's, which it can't download.
        variables = {"access_point_packages": ["nftables"], **extra}
        env = dict(
            os.environ,
            ANSIBLE_HOME=os.path.join(self.base, "ansible-home"),
            ANSIBLE_ROLES_PATH=ROLES,
            ANSIBLE_NOCOLOR="1",
            PATH=f"{self.bin}:{os.environ['PATH']}",
        )
        command = ["ansible-playbook", "-i", "localhost,", "-c", "local", path, "-e"]
        command += [f"@{REPO}/ansible/group_vars/all.yml", "-e", json.dumps(variables)]
        p = subprocess.run(command, capture_output=True, text=True, env=env)
        found = re.search(r"changed=(\d+)", p.stdout)
        return p.returncode, p.stdout + p.stderr, int(found[1]) if found else 0

    def apply(self, settings=None, **extra):
        """Applies the page's settings, or an unset gateway when there are none."""
        facts = UNSET_PAGE
        if settings is not None:
            with open(self.page, "w") as f:
                json.dump(settings, f)
            facts = READ_PAGE
        return self.play(APPLY_PLAY.replace("FACTS", facts), **extra)


@pytest.fixture
def run(board, tmp_path):
    # What a board has before the role runs: the configuration folder and NetworkManager's.
    folders = ("/etc/aes67-gateway", os.path.dirname(KEYFILE), os.path.dirname(CAPTIVE))
    for folder in (*folders, "/etc/modprobe.d"):
        os.makedirs(folder, exist_ok=True)
    yield Run(str(tmp_path))
    for path in LEFTOVERS:
        if os.path.isdir(path):
            shutil.rmtree(path)
        elif os.path.lexists(path):
            os.unlink(path)
    subprocess.run(["userdel", "aes67-setup"], capture_output=True)
    subprocess.run(["groupdel", "aes67-setup"], capture_output=True)


def read_connection():
    key_file = GLib.KeyFile()
    key_file.load_from_file(KEYFILE, GLib.KeyFileFlags.NONE)
    return key_file


SETUP = {"country": "GB", "ap_password": "correct horse", "address": "dhcp"}
