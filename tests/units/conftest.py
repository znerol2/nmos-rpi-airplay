"""The fixtures of the unit tests: the installed fake release, a clean state for each test, and
a data partition mounted as the initramfs mounts it."""

import os
import subprocess

import pytest

from helpers import REPO

from systemd_fakes import IDENTITY, LOG, STEER, UNITS, install, systemctl, write, write_identity


@pytest.fixture(scope="session")
def units():
    if not os.path.exists("/run/systemd/system"):
        pytest.skip("systemd is not PID 1 here; tests/run-all.sh starts a container for it")
    install()


@pytest.fixture
def fakes(units):
    """Clean state for each test: every unit stopped and the steering files removed."""
    yield
    systemctl("stop", *UNITS, "shairport-sync", check=False)
    systemctl("reset-failed", check=False)
    for name in os.listdir(STEER):
        os.unlink(os.path.join(STEER, name))
    write_identity(IDENTITY)
    write(LOG, "", 0o666)


def mount_points():
    with open("/proc/self/mounts") as f:
        return [line.split()[1] for line in f]


@pytest.fixture
def data_partition(units, tmp_path):
    """An ext4 partition on a loop device, mounted and bound over the services' folders by the
    initramfs's own script. The services must not run while the binds change."""
    image = tmp_path / "data.img"
    subprocess.run(["mke2fs", "-q", "-t", "ext4", str(image), "8M"], check=True)
    loop = subprocess.run(
        ["losetup", "--find", "--show", str(image)], capture_output=True, text=True, check=True
    ).stdout.strip()
    flag = tmp_path / "aes67-data-failed"
    script = os.path.join(REPO, "scripts", "aes67-data.sh")
    try:
        subprocess.run(["sh", script, "/", loop, str(flag)], check=True)
        yield "/var/lib/aes67-data"
    finally:
        systemctl("stop", *UNITS, "aes67-setup.service", check=False)
        for point in reversed(mount_points()):
            if point.startswith("/var/lib/aes67-") or point == "/var/lib/systemd/timesync":
                subprocess.run(["umount", point], check=True)
        subprocess.run(["losetup", "--detach", loop], check=True)
