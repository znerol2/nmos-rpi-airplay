"""The root folder of a built image boots under systemd with no failed unit, also with the
arguments of Raspberry Pi Imager's first-run setup.

This suite needs a built image, which the build script mounts and checks with image/boot-check.sh
in the build container. To run it by hand, mount the image's partitions (image/disk.sh does it),
and run with AES67_ROOTFS set to the root folder, in a container that has systemd-nspawn. Without
both, the tests skip.
"""

import os
import shutil
import subprocess

import pytest

from conftest import script

ROOTFS = os.environ.get("AES67_ROOTFS")

pytestmark = pytest.mark.skipif(
    not ROOTFS or not shutil.which("systemd-nspawn"),
    reason="needs a mounted image in AES67_ROOTFS and systemd-nspawn",
)


def test_the_built_root_boots_with_no_failed_unit_and_takes_imagers_arguments():
    result = subprocess.run(
        ["sh", script("boot-check.sh"), ROOTFS], capture_output=True, text=True, timeout=600
    )
    assert (result.returncode, result.stdout) == (0, "boot ok\n"), result.stdout + result.stderr
