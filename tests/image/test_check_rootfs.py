"""image/check-rootfs.py on a root folder: a clean image passes, and each piece of machine data
that an image mustn't carry is refused with the file's name."""

import os
import subprocess

import pytest

from helpers import REPO

CHECK = os.path.join(REPO, "image", "check-rootfs.py")
SHADOW = "root:!*:20000:0:99999:7:::\ndaemon:*:20000:0:99999:7:::\nnobody:!:20000::::::\n"
ACCESS_POINT = "[connection]\nid=setup\ntype=wifi\n\n[wifi]\nmode=ap\nssid=setup\n"
CLIENT = "[connection]\nid=home\ntype=wifi\n\n[wifi]\nssid=home\n"
CONNECTIONS = "etc/NetworkManager/system-connections"


def check(root):
    p = subprocess.run(["python3", "-I", CHECK, str(root)], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def write(root, name, text):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


@pytest.fixture
def root(tmp_path):
    write(tmp_path, "etc/machine-id", "uninitialized\n")
    write(tmp_path, "etc/shadow", SHADOW)
    write(tmp_path, "etc/ssh/sshd_config", "PermitRootLogin no\n")
    write(tmp_path, f"{CONNECTIONS}/setup.nmconnection", ACCESS_POINT)
    write(tmp_path, "home/gateway/.profile", "")
    # The build binds the container's /proc here. The check doesn't look inside.
    write(tmp_path, "proc/1/authorized_keys", "")
    return tmp_path


def test_a_clean_root_passes(root):
    assert check(root) == (0, "rootfs clean\n")


def test_a_missing_machine_id_is_refused(root):
    os.remove(root / "etc/machine-id")
    status, output = check(root)
    assert status == 1
    assert "/etc/machine-id" in output


PROBLEMS = {
    "machine id": ("etc/machine-id", "0123456789abcdef0123456789abcdef\n"),
    # systemd counts an empty file as an existing machine, so no first-boot unit runs.
    "empty machine id": ("etc/machine-id", ""),
    "host key": ("etc/ssh/ssh_host_ed25519_key", "-----BEGIN OPENSSH PRIVATE KEY-----\n"),
    "host public key": ("etc/ssh/ssh_host_rsa_key.pub", "ssh-rsa AAAA host\n"),
    "password hash": ("etc/shadow", SHADOW + "pi:$y$j9T$abc$def:20000:0:99999:7:::\n"),
    "empty password": ("etc/shadow", SHADOW + "pi::20000:0:99999:7:::\n"),
    "hash behind a lock": ("etc/shadow", SHADOW + "pi:!$y$j9T$abc$def:20000:0:99999:7:::\n"),
    "user key": ("home/pi/.ssh/authorized_keys", "ssh-ed25519 AAAA user\n"),
    "root key": ("root/.ssh/authorized_keys", ""),
    "wifi client": (f"{CONNECTIONS}/home.nmconnection", CLIENT),
}


@pytest.mark.parametrize("problem", PROBLEMS)
def test_each_piece_of_machine_data_is_refused_with_the_file_named(root, problem):
    name, text = PROBLEMS[problem]
    write(root, name, text)
    status, output = check(root)
    assert status == 1
    assert f"/{name}" in output
    assert "rootfs clean" not in output
