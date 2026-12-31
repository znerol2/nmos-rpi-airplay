"""image/check-appliance.py on a root folder: an appliance passes, and each way an image can fall
short of one is refused with the file's name."""

import gzip
import os
import subprocess

import pytest

from conftest import INITRAMFS_COMMANDS
from helpers import REPO

CHECK = os.path.join(REPO, "image", "check-appliance.py")
PASSWD = "root:x:0:0:root:/root:/bin/bash\ngateway:x:1000:1000::/home/gateway:/bin/bash\n"
OVERLAY = 'overlayroot="tmpfs:swap=0,recurse=0"\noverlayroot_cfgdisk="disabled"\n'
JOURNALD = "[Journal]\nStorage=volatile\nRuntimeMaxUse=16M\n"
SINK_HOOK = "/opt/aes67-gateway/current/scripts/aes67-sink-driver.sh"
SINK = f"install snd_bcm2835 /bin/sh {SINK_HOOK} $CMDLINE_OPTS\n"
# A cpio archive holds each file's name as plain text. An initramfs is a raw archive and then a
# gzip stream.
INITRAMFS = (
    b"07070100scripts/init-bottom/overlayroot\0 07070100lib/modules/x/kernel/fs/overlay.ko\0"
    b"07070100scripts/init-bottom/aes67-data\0 07070100scripts/aes67-data.sh\0"
    b"07070100scripts/aes67-data-device.sh\0 07070100scripts/aes67-twin-cards.sh\0"
) + b"".join(b" 07070100usr/bin/" + name.encode() + b"\0" for name in INITRAMFS_COMMANDS)
# The lines of the base image's config.txt that decide what the Pi 3 and the Pi 4 boot.
CONFIG = """dtparam=audio=on
auto_initramfs=1
arm_64bit=1

[cm4]
otg_mode=1

[pi5]
dtoverlay=nospi10

[all]
"""
KERNEL = "6.1.0-test-rpi-v8"
RELEASE = "opt/aes67-gateway/releases/one"


def initramfs(content):
    return b"07070100early/microcode\0" + gzip.compress(content)


def check(root):
    p = subprocess.run(["python3", "-I", CHECK, str(root)], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def write(root, name, data):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data if isinstance(data, bytes) else data.encode())


@pytest.fixture
def root(tmp_path):
    write(tmp_path, "etc/passwd", PASSWD)
    write(tmp_path, "etc/cloud/cloud-init.disabled", "")
    write(tmp_path, "etc/overlayroot.local.conf", OVERLAY)
    write(tmp_path, "etc/systemd/journald.conf.d/50-aes67.conf", JOURNALD)
    write(tmp_path, "etc/modprobe.d/aes67-sink.conf", SINK)
    write(tmp_path, "boot/firmware/user-data", "#cloud-config\n")
    write(tmp_path, "boot/firmware/config.txt", CONFIG)
    write(tmp_path, "boot/firmware/kernel8.img", "")
    write(tmp_path, "boot/firmware/initramfs8", initramfs(INITRAMFS))
    write(tmp_path, "boot/firmware/initramfs_2712", initramfs(INITRAMFS))
    # The release link is absolute, as on a board, so it points outside the root folder.
    write(tmp_path, f"{RELEASE}/modules/{KERNEL}/snd-bcm2835.ko", "")
    write(tmp_path, f"{RELEASE}/scripts/aes67-sink-driver.sh", "")
    os.symlink(f"/{RELEASE}", tmp_path / "opt/aes67-gateway/current")
    (tmp_path / "lib/modules" / KERNEL).mkdir(parents=True)
    return tmp_path


def test_an_appliance_passes(root):
    assert check(root) == (0, "appliance ok\n")


def remove(name):
    def apply(root):
        os.remove(root / name)

    return apply


def replace(name, data):
    def apply(root):
        write(root, name, data)

    return apply


def no_initramfs(root):
    os.remove(root / "boot/firmware/initramfs8")
    os.remove(root / "boot/firmware/initramfs_2712")


def unmodule(root):
    os.rmdir(root / "lib/modules" / KERNEL)


FAULTS = {
    "sudo": (replace("usr/bin/sudo", ""), "/usr/bin/sudo"),
    "another uid 1000": (replace("etc/passwd", PASSWD + "pi:x:1000:1000:::\n"), "pi"),
    "active cloud-init": (remove("etc/cloud/cloud-init.disabled"), "cloud-init.disabled"),
    "missing user-data": (remove("boot/firmware/user-data"), "/boot/firmware/user-data"),
    "no overlayroot setting": (remove("etc/overlayroot.local.conf"), "overlayroot.local.conf"),
    "overlayroot on the data partition": (
        replace("etc/overlayroot.local.conf", OVERLAY.replace("tmpfs:", "device:dev=/dev/x,")),
        "overlayroot.local.conf",
    ),
    "a journal on the card": (
        replace("etc/systemd/journald.conf.d/50-aes67.conf", "[Journal]\n"),
        "50-aes67.conf",
    ),
    "no modprobe hook": (remove("etc/modprobe.d/aes67-sink.conf"), "aes67-sink.conf"),
    "no hook script": (remove(f"{RELEASE}/scripts/aes67-sink-driver.sh"), SINK_HOOK),
    "no initramfs": (no_initramfs, "/boot/firmware"),
    "no initramfs8": (remove("boot/firmware/initramfs8"), "/boot/firmware/initramfs8"),
    "no kernel8.img": (remove("boot/firmware/kernel8.img"), "/boot/firmware/kernel8.img"),
    "no config.txt": (remove("boot/firmware/config.txt"), "/boot/firmware/config.txt"),
    "initramfs without the script": (
        replace("boot/firmware/initramfs_2712", initramfs(b"/overlay.ko")),
        "/boot/firmware/initramfs_2712",
    ),
    "initramfs without the module": (
        replace("boot/firmware/initramfs8", INITRAMFS.replace(b"/overlay.ko", b"")),
        "/boot/firmware/initramfs8",
    ),
    "initramfs without the data partition": (
        replace("boot/firmware/initramfs8", INITRAMFS.replace(b"init-bottom/aes67-data", b"")),
        "/boot/firmware/initramfs8",
    ),
    "initramfs without the twin card check": (
        replace("boot/firmware/initramfs8", INITRAMFS.replace(b"cards.sh\0", b"cards.sh FLAG &&")),
        "/boot/firmware/initramfs8",
    ),
    "initramfs with the analog driver": (
        replace("boot/firmware/initramfs8", initramfs(INITRAMFS + b"/snd-bcm2835.ko\0")),
        "/boot/firmware/initramfs8",
    ),
    "initramfs with the compressed analog driver": (
        replace("boot/firmware/initramfs8", initramfs(INITRAMFS + b"/snd-bcm2835.ko.xz\0")),
        "/boot/firmware/initramfs8",
    ),
    "no modules for the kernel": (unmodule, f"/lib/modules/{KERNEL}"),
}


@pytest.mark.parametrize("fault", FAULTS)
def test_each_fault_is_refused_with_the_file_named(root, fault):
    plant, named = FAULTS[fault]
    plant(root)
    status, output = check(root)
    assert status == 1
    assert named in output
    assert "appliance ok" not in output


def test_a_module_list_that_names_the_analog_driver_isnt_the_driver(root):
    listed = INITRAMFS + b" 07070100modules.order\0kernel/sound/arm/bcm2835/snd-bcm2835.ko\n"
    write(root, "boot/firmware/initramfs8", initramfs(listed))
    assert check(root) == (0, "appliance ok\n")


@pytest.mark.parametrize("command", INITRAMFS_COMMANDS)
def test_an_initramfs_without_a_command_of_the_data_scripts_is_refused(root, command):
    entry = b"usr/bin/" + command.encode() + b"\0"
    write(root, "boot/firmware/initramfs_2712", initramfs(INITRAMFS.replace(entry, b"")))
    status, output = check(root)
    assert status == 1
    assert f"/boot/firmware/initramfs_2712: has no {command}," in output
