"""The setup page's units and polkit rule under systemd, with the real polkitd and system bus.

The page's socket listens only on wlan0. Here wlan0 and lan0 are each one end of a veth pair. The
other ends sit in network namespaces that play a phone on the access point and a computer on the
Ethernet network, so that requests arrive on each link itself.
"""

import os
import shutil
import subprocess
import sys

import pytest

from systemd_fakes import RELEASE, show, systemctl, wait_until, write
from helpers import REPO

sys.path.insert(0, os.path.join(REPO, "setup"))

import auth
import store

APPLY = "[Service]\nExecStart=/bin/sleep infinity\n"
# Stands in for the reboot itself. The empty line clears the unit's own command.
NO_REBOOT = "[Service]\nExecStart=\nExecStart=/bin/touch /run/aes67-rebooted\n"
STATE = "/var/lib/aes67-setup"
PAGE_PASSWORD = "page-secret-42"
# A phone logs in and saves, as a browser does.
SAVE_FROM_PHONE = f"""
import http.client, urllib.parse
def post(path, fields, cookie=""):
    conn = http.client.HTTPConnection("10.42.0.1", 80, timeout=10)
    headers = {{"Origin": "http://10.42.0.1", "Cookie": cookie}}
    headers["Content-Type"] = "application/x-www-form-urlencoded"
    conn.request("POST", path, urllib.parse.urlencode(fields), headers)
    response = conn.getresponse()
    return response.status, response.getheader("Set-Cookie", "").split(";")[0]
status, cookie = post("/login", {{"password": "{PAGE_PASSWORD}"}})
print(status, post("/save", {{"country": "GB", "address": "dhcp"}}, cookie)[0])
"""


def run(*command):
    return subprocess.run(command, capture_output=True, text=True)


def as_page_user(*command):
    return run("runuser", "-u", "aes67-setup", "--", *command)


def install_setup():
    if run("id", "aes67-setup").returncode:
        run("useradd", "-r", "-U", "-s", "/usr/sbin/nologin", "aes67-setup")
    shutil.copytree(f"{REPO}/setup", f"{RELEASE}/setup", dirs_exist_ok=True)
    for name in ("aes67-setup.socket", "aes67-setup.service", "aes67-reboot.service"):
        shutil.copy(f"{REPO}/scripts/{name}", "/etc/systemd/system/")
    shutil.copy(f"{REPO}/scripts/aes67-setup.rules", "/etc/polkit-1/rules.d/50-aes67-setup.rules")
    write("/etc/systemd/system/aes67-apply.service", APPLY, 0o644)
    os.makedirs("/etc/systemd/system/aes67-reboot.service.d", exist_ok=True)
    write("/etc/systemd/system/aes67-reboot.service.d/test.conf", NO_REBOOT, 0o644)
    # In a container, systemd follows devices only when udev ran as it started, which it doesn't
    # at boot. A re-execution starts it over with udev running.
    systemctl("daemon-reexec")
    # Enabled only: the socket starts once wlan0 appears.
    systemctl("enable", "aes67-setup.socket")
    systemctl("restart", "polkit")


def add_link(name, address, peer, peer_address):
    if run("ip", "link", "show", name).returncode == 0:
        return
    if peer not in run("ip", "netns", "list").stdout.split():
        subprocess.run(["ip", "netns", "add", peer], check=True)
    for command in (
        f"ip link add {name} type veth peer name {peer}0 netns {peer}",
        f"ip addr add {address}/24 dev {name}",
        f"ip link set {name} up",
        f"ip -n {peer} addr add {peer_address}/24 dev {peer}0",
        f"ip -n {peer} link set {peer}0 up",
    ):
        subprocess.run(command.split(), check=True)


def get_from(namespace, url):
    """The HTTP status, or the error, of a GET from inside namespace."""
    code = f"import urllib.request; print(urllib.request.urlopen({url!r}, timeout=3).status)"
    return run("ip", "netns", "exec", namespace, "python3", "-c", code)


@pytest.fixture(scope="module")
def setup_units(units):
    install_setup()
    add_link("wlan0", "10.42.0.1", "phone", "10.42.0.2")
    add_link("lan0", "192.0.2.1", "wired", "192.0.2.2")
    assert wait_until(lambda: show("aes67-setup.socket", "ActiveState") == "active", 10)
    yield
    systemctl("stop", "aes67-setup.service", "aes67-apply.service", check=False)


def test_a_connection_on_wlan0_starts_the_page_as_its_own_user(setup_units):
    result = get_from("phone", "http://10.42.0.1/")
    assert result.stdout.strip() == "200", result.stderr
    pid = show("aes67-setup.service", "MainPID")
    with open(f"/proc/{pid}/status") as f:
        uid = next(line.split()[1] for line in f if line.startswith("Uid:"))
    assert uid == run("id", "-u", "aes67-setup").stdout.strip()


def test_the_page_is_not_served_on_ethernet(setup_units):
    result = get_from("wired", "http://192.0.2.1/")
    assert result.returncode != 0
    assert "Connection refused" in result.stderr


def test_the_socket_comes_back_with_wlan0(setup_units):
    subprocess.run(["ip", "link", "del", "wlan0"], check=True)
    assert wait_until(lambda: show("aes67-setup.socket", "ActiveState") != "active", 10)
    add_link("wlan0", "10.42.0.1", "phone", "10.42.0.2")
    assert wait_until(lambda: show("aes67-setup.socket", "ActiveState") == "active", 10)
    assert get_from("phone", "http://10.42.0.1/").stdout.strip() == "200"


def test_the_page_owns_its_folder_on_the_data_partition(setup_units, data_partition):
    # systemd gives the folder its owner when the page starts.
    systemctl("stop", "aes67-setup.service")
    assert get_from("phone", "http://10.42.0.1/").stdout.strip() == "200"
    info = os.stat(os.path.join(data_partition, "setup"))
    page_user = int(run("id", "-u", "aes67-setup").stdout)
    assert (info.st_uid, info.st_mode & 0o7777) == (page_user, 0o700)
    assert os.stat(STATE).st_ino == info.st_ino


def seed_setup():
    """The two files of a gateway that is set up, owned by the page's user."""
    os.makedirs(STATE, mode=0o700, exist_ok=True)
    store.write_settings(
        STATE, {"country": "GB", "ap_password": "wifi-secret-42", "address": "dhcp"}
    )
    store.replace(STATE, store.PASSWORD, auth.hash_password(PAGE_PASSWORD))
    for path in (STATE, f"{STATE}/settings.json", f"{STATE}/password"):
        shutil.chown(path, "aes67-setup", "aes67-setup")


def test_the_page_itself_starts_the_apply_after_a_save(setup_units):
    systemctl("stop", "aes67-apply.service", "aes67-setup.service")
    seed_setup()
    result = run("ip", "netns", "exec", "phone", "python3", "-c", SAVE_FROM_PHONE)
    assert result.stdout.split() == ["303", "200"], result.stdout + result.stderr
    assert wait_until(lambda: show("aes67-apply.service", "ActiveState") == "active", 5)


def test_the_page_user_may_start_the_apply(setup_units):
    result = as_page_user("systemctl", "--no-ask-password", "start", "aes67-apply.service")
    assert result.returncode == 0, result.stderr
    assert show("aes67-apply.service", "ActiveState") == "active"


def test_the_page_user_may_start_the_reboot(setup_units):
    result = as_page_user("systemctl", "--no-ask-password", "start", "aes67-reboot.service")
    assert result.returncode == 0, result.stderr
    assert os.path.exists("/run/aes67-rebooted")
    os.remove("/run/aes67-rebooted")


@pytest.mark.parametrize(
    "command",
    [
        ["systemctl", "--no-ask-password", "stop", "aes67-apply.service"],
        ["systemctl", "--no-ask-password", "restart", "aes67-apply.service"],
        ["systemctl", "--no-ask-password", "start", "aes67-gateway.service"],
        ["systemctl", "--no-ask-password", "stop", "aes67-reboot.service"],
        ["systemctl", "--no-ask-password", "start", "reboot.target"],
        ["systemd-run", "--no-ask-password", "--unit", "aes67-apply-2", "/bin/true"],
    ],
    ids=["stop", "restart", "other-unit", "stop-reboot", "reboot-target", "transient-unit"],
)
def test_the_page_user_may_do_nothing_else(setup_units, command):
    systemctl("start", "aes67-apply.service")
    pid = show("aes67-apply.service", "MainPID")
    result = as_page_user(*command)
    assert result.returncode != 0
    assert "denied" in result.stderr or "authentication required" in result.stderr
    assert show("aes67-apply.service", "MainPID") == pid
    assert show("aes67-gateway.service", "ActiveState") == "inactive"
