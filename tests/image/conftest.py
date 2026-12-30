"""Fixtures of the image suite: a small fake of the Raspberry Pi OS image, with a FAT boot
partition and an ext4 root partition behind it. The suite runs in the privileged container
because mounting a disk image needs loop devices. Nothing here downloads anything."""

import os
import shutil
import subprocess

import pytest

from helpers import REPO

SECTOR = 512
BOOT_START, BOOT_SECTORS = 2048, 16384
ROOT_START, ROOT_SECTORS = 18432, 100000
IMAGE_SECTORS = 131072
DISK_ID = "0x1234abcd"
# What a root folder of Raspberry Pi OS has that the image scripts need.
ROOT_FOLDERS = ("usr/sbin", "proc", "sys", "dev", "boot/firmware", "etc", "tmp", "var/tmp")


def run(*command, **kwargs):
    return subprocess.run(command, capture_output=True, text=True, **kwargs)


def make_root_partition(image, staging):
    for folder in ROOT_FOLDERS:
        os.makedirs(staging / folder)
    (staging / "etc" / "marker").write_text("root partition\n")
    offset = ROOT_START * SECTOR
    size = f"{ROOT_SECTORS}s"
    command = [
        "mke2fs",
        "-q",
        "-t",
        "ext4",
        "-T",
        "default",
        "-d",
        str(staging),
        "-E",
        f"offset={offset}",
    ]
    subprocess.run(command + [str(image), size], check=True)


def make_boot_partition(image):
    command = ["mkfs.vfat", "--offset", str(BOOT_START), str(image), str(BOOT_SECTORS // 2)]
    subprocess.run(command, check=True, capture_output=True)
    # Bytes in the data area stand for the boot files.
    with open(image, "r+b") as f:
        f.seek((BOOT_START + BOOT_SECTORS - 8) * SECTOR)
        f.write(bytes(range(256)) * 16)


def make_fake_base(image, staging):
    with open(image, "wb") as f:
        f.truncate(IMAGE_SECTORS * SECTOR)
    table = f"""label: dos
label-id: {DISK_ID}
start={BOOT_START}, size={BOOT_SECTORS}, type=c
start={ROOT_START}, size={ROOT_SECTORS}, type=83
"""
    subprocess.run(["sfdisk", "--quiet", str(image)], input=table, text=True, check=True)
    make_boot_partition(image)
    make_root_partition(image, staging)


@pytest.fixture
def base_image(tmp_path):
    """The path of a fake 64 MiB image whose partition 2 has /etc/marker."""
    image = tmp_path / "base.img"
    make_fake_base(image, tmp_path / "staging")
    return image


def script(name):
    return os.path.join(REPO, "image", name)


LOOP_MAJOR = 7


def attach(image):
    """A loop device for the image file. The container has no udev, so a missing node is made."""
    loop = run("losetup", "--find").stdout.split()[0]
    if not os.path.exists(loop):
        os.mknod(loop, 0o660 | 0o060000, os.makedev(LOOP_MAJOR, int(loop[len("/dev/loop") :])))
    subprocess.run(["losetup", loop, str(image)], check=True)
    return loop


# Every command that the initramfs's data scripts run, and the ones that the initramfs has as
# their own binaries, as a built image shows: every other one is a busybox applet.
INITRAMFS_COMMANDS = (
    "awk",
    "basename",
    "blkid",
    "cat",
    "chmod",
    "chown",
    "dirname",
    "e2fsck",
    "mkdir",
    "mount",
    "readlink",
    "stat",
    "umount",
    "wipefs",
)
COPIED = ("e2fsck", "blkid", "wipefs")
BUSYBOX = "/usr/bin/busybox"


def toolset(folder, kind):
    """A folder with only the initramfs's commands, for PATH: busybox applets, with the copied
    tools from the host, as in the initramfs, or every tool from the host. Returns the shell."""
    folder.mkdir()
    for name in INITRAMFS_COMMANDS:
        applet = kind == "busybox" and name not in COPIED
        os.symlink(BUSYBOX if applet else shutil.which(name), folder / name)
    return [BUSYBOX, "sh"] if kind == "busybox" else ["/bin/sh"]
