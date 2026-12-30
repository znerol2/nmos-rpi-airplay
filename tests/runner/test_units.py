"""The gateway's systemd units, checked by systemd-analyze verify against an installed release.

The units run programs from /opt/aes67-gateway/current, so the test links a release there whose
scripts are the repository's. The test container is thrown away after the run.
"""

import glob
import os
import re
import shutil
import subprocess

import pytest

from helpers import REPO

RELEASE = "/opt/aes67-gateway/releases/test"
PROGRAMS = (RELEASE + "/root/usr/sbin/ptp4l", RELEASE + "/bin/nqptp")


@pytest.fixture(scope="module")
def units(tmp_path_factory):
    os.makedirs(RELEASE + "/root/usr/sbin", exist_ok=True)
    os.makedirs(RELEASE + "/bin", exist_ok=True)
    if not os.path.lexists(RELEASE + "/scripts"):
        os.symlink(os.path.join(REPO, "scripts"), RELEASE + "/scripts")
    if not os.path.lexists("/opt/aes67-gateway/current"):
        os.symlink(RELEASE, "/opt/aes67-gateway/current")
    for program in PROGRAMS:
        with open(program, "w") as f:
            f.write("#!/bin/sh\n")
        os.chmod(program, 0o755)
    folder = tmp_path_factory.mktemp("units")
    for kind in ("service", "socket", "timer"):
        for unit in glob.glob(os.path.join(REPO, "scripts", "aes67-*." + kind)):
            shutil.copy(unit, folder)
    # The units that only the appliance image installs.
    for unit in glob.glob(os.path.join(REPO, "ansible/roles/appliance/files/aes67-*.service")):
        shutil.copy(unit, folder)
    # A template is checked through an instance.
    os.rename(folder / "aes67-qos@.service", folder / "aes67-qos@eth0.service")
    return sorted(str(path) for path in folder.iterdir())


def test_systemd_accepts_every_unit(units):
    p = subprocess.run(["systemd-analyze", "verify", *units], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr
    assert p.stderr == "", p.stderr


def setting(path, pattern):
    with open(os.path.join(REPO, "scripts", path)) as f:
        return int(re.search(pattern, f.read(), re.M).group(1))


def test_the_first_start_after_a_boot_waits_out_the_clock_step():
    # After a boot, ptp4l took 134 s to make its first step from a stale clock stamp, and the
    # rest of the start takes about 25 s. The start must wait for both, not fail and restart.
    wait = setting("aes67-run-clock.sh", r"^CLOCK_WAIT_S=(\d+)$")
    timeout = setting("aes67-gateway.service", r"^TimeoutStartSec=(\d+)$")
    assert wait >= 180
    assert timeout >= wait + 60


def test_a_dhcp_server_that_is_away_for_nine_minutes_doesnt_use_up_the_start_limit():
    # A round is the lease wait plus RestartSec. The starts that fall in one limit interval,
    # counting the one that begins it, must stay below the burst.
    lease_wait = setting("aes67-run-folder.sh", r'wait_for (\d+) "DHCP lease"')
    restart = setting("aes67-gateway.service", r"^RestartSec=(\d+)$")
    interval = setting("aes67-gateway.service", r"^StartLimitIntervalSec=(\d+)$")
    burst = setting("aes67-gateway.service", r"^StartLimitBurst=(\d+)$")
    assert interval // (lease_wait + restart) + 1 <= burst - 3, "leave room for other restarts"


def test_one_start_waits_for_the_lease_and_the_clock_and_then_the_rest():
    lease_wait = setting("aes67-run-folder.sh", r'wait_for (\d+) "DHCP lease"')
    clock_wait = setting("aes67-run-clock.sh", r"^CLOCK_WAIT_S=(\d+)$")
    timeout = setting("aes67-gateway.service", r"^TimeoutStartSec=(\d+)$")
    assert timeout >= lease_wait + clock_wait + 25 + 30
