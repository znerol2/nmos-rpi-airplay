"""aes67-status.service under systemd: the writer runs as its own user in the namespace, asks a
real ptp4l on the veth link of the fake namespace, reads a mock adapter there, and follows the namespace unit.
"""

import json
import os
import subprocess

import pytest

from systemd_fakes import CONFIG, STEER, RELEASE, show, systemctl, wait_until, write
from helpers import REPO

STATUS = "/run/aes67-status/status.json"
SBIN = f"{RELEASE}/root/usr/sbin"


def run(*command):
    return subprocess.run(command, capture_output=True, text=True)


def active(unit):
    return show(unit, "ActiveState") == "active"


def status():
    with open(STATUS) as f:
        return json.load(f)


def read_port_state():
    return os.path.exists(STATUS) and status()["ptp"]["port_state"] is not None


@pytest.fixture
def real_ptp(fakes):
    """The real ptp4l and pmc in place of the fake, with the veth link of the fake namespace as ptpmv0."""
    write(f"{STEER}/server", "", 0o644)
    os.rename(f"{SBIN}/ptp4l", f"{SBIN}/ptp4l.fake")
    os.symlink("/usr/sbin/ptp4l", f"{SBIN}/ptp4l")
    os.symlink("/usr/sbin/pmc", f"{SBIN}/pmc")
    yield
    os.unlink(f"{SBIN}/pmc")
    os.unlink(f"{SBIN}/ptp4l")
    os.rename(f"{SBIN}/ptp4l.fake", f"{SBIN}/ptp4l")


@pytest.fixture
def adapter(real_ptp):
    """Starts the namespace and a mock adapter on its loopback."""
    systemctl("start", "aes67-netns")
    run("ip", "-n", "aes67-mv", "link", "set", "lo", "up")
    mock = subprocess.Popen(
        ["ip", "netns", "exec", "aes67-mv", "python3", f"{REPO}/nmos/mock_adapter.py"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    yield
    mock.kill()
    mock.wait()


def test_the_writer_runs_as_its_own_user_in_ptp4ls_group_and_reads_the_gateway(adapter):
    assert wait_until(lambda: read_port_state() and status()["ptp"]["state"], 30), run(
        "journalctl", "-u", "aes67-status", "-o", "cat"
    ).stdout
    pid = show("aes67-status", "MainPID")
    with open(f"/proc/{pid}/status") as f:
        ids = dict(line.split(":", 1) for line in f)
    assert ids["Uid"].split()[0] == run("id", "-u", "aes67-status").stdout.strip()
    assert ids["Gid"].split()[0] == run("getent", "group", "aes67-ptp").stdout.split(":")[2]
    assert show("aes67-status", "DynamicUser") == "no"
    assert status()["ptp"]["state"] == "valid"
    assert status()["gateway"]["unit"] == show("aes67-gateway", "ActiveState")
    assert status()["board"]["eth_speed_mbps"] != 0
    assert os.stat("/run/aes67-status/ptp").st_mode & 0o7777 == 0o750


def test_the_setup_page_can_read_the_file(adapter):
    assert wait_until(lambda: os.path.exists(STATUS), 15)
    if run("id", "aes67-setup").returncode:
        run("useradd", "-r", "-U", "-s", "/usr/sbin/nologin", "aes67-setup")
    result = run("runuser", "-u", "aes67-setup", "--", "cat", STATUS)
    assert result.returncode == 0, result.stderr


def test_the_writer_stops_and_starts_with_the_namespace_unit(real_ptp):
    systemctl("start", "aes67-netns")
    assert wait_until(lambda: active("aes67-status"), 10)
    systemctl("stop", "aes67-netns")
    assert wait_until(lambda: not active("aes67-status"), 10)
    systemctl("start", "aes67-netns")
    assert wait_until(lambda: active("aes67-status"), 10)
    assert show("aes67-status", "NRestarts") == "0"


def failed_units():
    return systemctl("--failed", "--no-legend", "--plain", check=False).stdout


def test_a_failed_first_start_of_the_namespace_unit_leaves_nothing_failed(real_ptp):
    write(f"{STEER}/netns-fails", "", 0o644)
    systemctl("start", "--no-block", "aes67-netns")
    assert wait_until(lambda: show("aes67-netns", "NRestarts") != "0", 10)
    os.unlink(f"{STEER}/netns-fails")
    assert wait_until(lambda: active("aes67-status"), 15)
    assert "aes67-" not in failed_units()
    assert show("aes67-status", "NRestarts") == "0"


def test_a_gateway_without_an_identity_starts_no_writer(real_ptp):
    os.unlink(f"{CONFIG}/identity.env")
    systemctl("start", "aes67-netns", check=False)
    assert not active("aes67-status")
    assert "aes67-" not in failed_units()
    assert show("aes67-status", "NRestarts") == "0"
