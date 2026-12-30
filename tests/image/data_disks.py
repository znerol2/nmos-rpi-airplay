"""Disks for the tests of scripts/aes67-data-device.sh: disk images with a real MBR partition
table on loop devices, so that each partition has a PARTUUID, as on an SD card. The kernel's
sysfs lists the partitions, a fake mount table names the root, and a /dev of the test's own holds
the partition nodes. That /dev is a tmpfs of its own, because systemd mounts /tmp with nodev."""

import os
import subprocess
import time

from conftest import run, toolset
from helpers import REPO

SCRIPT = os.path.join(REPO, "scripts", "aes67-data-device.sh")
ROOT_RO = "/root/media/root-ro"
SYSFS = "/sys/class/block"
SECTORS = 16384
# Partitions 1 and 2 take 1 MiB each, and partition 3 takes 4 MiB, room enough for ext4.
SIZES = {1: 2048, 2: 2048, 3: 8192}
WAIT_SECONDS = 5


def partition_table(numbers):
    lines = ["label: dos"]
    start = 2048
    for number in numbers:
        lines.append(f"start={start}, size={SIZES[number]}, type=83")
        start += SIZES[number]
    return "\n".join(lines) + "\n"


def partition_numbers(name):
    """The device numbers of a partition once the kernel lists it. Where udev runs, as under
    systemd, it reads the partition table again after losetup, so the partitions go and come back
    with new numbers: wait for udev first."""
    subprocess.run(["udevadm", "settle"], capture_output=True)
    deadline = time.monotonic() + WAIT_SECONDS
    while not os.path.exists(f"{SYSFS}/{name}/dev") and time.monotonic() < deadline:
        time.sleep(0.05)
    with open(f"{SYSFS}/{name}/dev") as f:
        major, minor = f.read().split(":")
    return int(major), int(minor)


class Disks:
    """Each disk is a loop device with partitions 1 to N. find() runs the script on a root."""

    def __init__(self, base, tools):
        self.base = base
        self.tools = base / "tools"
        self.shell = toolset(self.tools, tools)
        self.dev = base / "dev"
        self.dev.mkdir()
        subprocess.run(["mount", "-t", "tmpfs", "tmpfs", str(self.dev)], check=True)
        self.loops = []

    def disk(self, partitions=3):
        """A new disk with partitions 1 to N, and the kernel name of each, from 1."""
        image = self.base / f"disk{len(self.loops)}.img"
        with open(image, "wb") as f:
            f.truncate(SECTORS * 512)
        table = partition_table(range(1, partitions + 1))
        subprocess.run(["sfdisk", "--quiet", str(image)], input=table, text=True, check=True)
        loop = run("losetup", "--find", "--show", "--partscan", str(image)).stdout.strip()
        assert loop, f"no loop device for {image}"
        self.loops.append(loop)
        names = [f"{os.path.basename(loop)}p{n}" for n in range(1, partitions + 1)]
        for name in names:
            major, minor = partition_numbers(name)
            os.mknod(self.dev / name, 0o660 | 0o060000, os.makedev(major, minor))
        return names

    def node(self, name):
        return str(self.dev / name)

    def ext4(self, name, label):
        subprocess.run(["mke2fs", "-q", "-t", "ext4", "-L", label, self.node(name)], check=True)

    def shim(self, tool, status):
        """Replaces a probe tool with one that prints nothing and exits with the status."""
        path = self.tools / tool
        path.unlink()
        path.write_text(f"#!/bin/sh\nexit {status}\n")
        path.chmod(0o755)

    def find(self, *mounted):
        mounts = self.base / "mounts"
        mounts.write_text("".join(f"/dev/{name} {ROOT_RO} ext4 ro 0 0\n" for name in mounted))
        env = dict(
            os.environ,
            PATH=str(self.tools),
            AES67_MOUNTS=str(mounts),
            AES67_BLOCK=SYSFS,
            AES67_DEV=str(self.dev),
        )
        return run(*self.shell, SCRIPT, ROOT_RO, str(self.base / "flag"), env=env)

    def flag(self):
        path = self.base / "flag"
        return path.read_text() if path.exists() else None

    def detach(self):
        subprocess.run(["umount", str(self.dev)], check=True)
        for loop in self.loops:
            subprocess.run(["losetup", "--detach", loop], check=True)
