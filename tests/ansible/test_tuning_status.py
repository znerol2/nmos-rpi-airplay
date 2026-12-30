"""The tuning report's receive batching line, against fake sysfs trees of a Pi 3 and a Pi 4."""

import os
import subprocess

import pytest

from helpers import REPO

SCRIPT = os.path.join(REPO, "ansible", "roles", "verify", "files", "tuning-status.sh")


def fake_sysfs(root, eth0_driver, turbo_mode):
    """Every board's kernel has smsc95xx built in, so its module folder is always there."""
    parameters = root / "module" / "smsc95xx" / "parameters"
    parameters.mkdir(parents=True)
    (parameters / "turbo_mode").write_text(turbo_mode + "\n")
    device = root / "class" / "net" / "eth0" / "device"
    device.mkdir(parents=True)
    os.symlink("../../../../bus/drivers/" + eth0_driver, device / "driver")
    return root


@pytest.mark.parametrize(
    "eth0_driver, turbo_mode, state",
    [
        ("smsc95xx", "N", "active"),
        ("smsc95xx", "Y", "missing"),
        ("bcmgenet", "Y", "not needed on this board"),
    ],
)
def test_receive_batching_counts_only_on_the_usb_ethernet_chip(
    tmp_path, eth0_driver, turbo_mode, state
):
    sysfs = fake_sysfs(tmp_path, eth0_driver, turbo_mode)
    env = dict(os.environ, AES67_SYSFS=str(sysfs))
    output = subprocess.run(["sh", SCRIPT, "stock"], capture_output=True, text=True, env=env).stdout
    assert f"Ethernet receive batching off: {state}\n" in output
