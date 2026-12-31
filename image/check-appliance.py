"""Checks that a mounted image's root folder is set up as the appliance:

    python3 -I check-appliance.py ROOT_FOLDER

Nobody gets root or a password login, cloud-init is off, the root runs under overlayroot in RAM
with an initramfs that mounts the data partition, the Pi 3 and Pi 4 boot that initramfs, the
journal stays in RAM, the analog driver loads through the model's hook, and the boot partition and
the modules match the release. Prints each problem with the file's path in the image and exits 1
when there is one; prints "appliance ok" and exits 0 otherwise.
"""

import glob
import os
import re
import sys
import zlib

SINK_HOOK = "/opt/aes67-gateway/current/scripts/aes67-sink-driver.sh"
# The lines that each file must hold.
SETTINGS = {
    "etc/overlayroot.local.conf": (
        'overlayroot="tmpfs:swap=0,recurse=0"',
        'overlayroot_cfgdisk="disabled"',
    ),
    "etc/systemd/journald.conf.d/50-aes67.conf": ("Storage=volatile", "RuntimeMaxUse=16M"),
    "etc/modprobe.d/aes67-sink.conf": (f"install snd_bcm2835 /bin/sh {SINK_HOOK} $CMDLINE_OPTS",),
}
# A cpio archive ends each file's name with a NUL. A script that only names another doesn't count.
INITRAMFS_PARTS = {
    "overlayroot script": b"scripts/init-bottom/overlayroot",
    "overlay module": b"/overlay.ko",
    "data partition script": b"scripts/init-bottom/aes67-data\0",
    "data partition helper": b"scripts/aes67-data.sh\0",
    "twin card check": b"scripts/aes67-twin-cards.sh\0",
    "data partition finder": b"scripts/aes67-data-device.sh\0",
}
# The commands that the data partition's scripts run, as busybox links or copied tools. Each is
# a file in bin/ or sbin/, also under usr/, and a cpio archive ends each name with a NUL.
INITRAMFS_COMMANDS = """awk basename blkid cat chmod chown dirname e2fsck mkdir mount readlink stat
umount wipefs""".split()
# The kernel would load the analog driver from the initramfs, before the modprobe hook exists. A
# cpio archive ends each file's name with a NUL; a list such as modules.order names it too.
INITRAMFS_REFUSED = re.compile(rb"/snd-bcm2835\.ko(\.[a-z]+)?\0")


def read(root, name):
    with open(os.path.join(root, name)) as f:
        return f.read()


def account_problems(root):
    if any(os.path.exists(os.path.join(root, f"usr/{d}/sudo")) for d in ("bin", "sbin")):
        yield "/usr/bin/sudo: the appliance has no sudo"
    for line in read(root, "etc/passwd").splitlines():
        user, _, uid = line.split(":")[:3]
        if uid == "1000" and user != "gateway":
            yield f"/etc/passwd: {user} has uid 1000, which belongs to gateway"


def cloud_init_problems(root):
    if not os.path.exists(os.path.join(root, "etc/cloud/cloud-init.disabled")):
        yield "/etc/cloud/cloud-init.disabled: cloud-init isn't turned off"
    if not os.path.exists(os.path.join(root, "boot/firmware/user-data")):
        yield "/boot/firmware/user-data: Imager's cloud files are missing"


def settings_problems(root):
    for name, settings in SETTINGS.items():
        path = os.path.join(root, name)
        lines = read(root, name).splitlines() if os.path.exists(path) else []
        for setting in settings:
            if setting not in lines:
                yield f"/{name}: needs the line {setting}"


def release_file(root, name):
    """A file of the current release in the image. The link "current" is absolute, so it is read
    inside the image."""
    link = os.path.join(root, "opt/aes67-gateway/current")
    target = os.readlink(link) if os.path.islink(link) else "/opt/aes67-gateway/current"
    return os.path.join(root, target.lstrip("/"), name)


def sink_hook_problems(root):
    if not os.path.isfile(release_file(root, "scripts/aes67-sink-driver.sh")):
        yield f"{SINK_HOOK}: the release has no hook for the analog driver"


# The firmware of a Pi 3 and a Pi 4 boots the 64-bit kernel8.img, and with auto_initramfs the
# initramfs8 that pairs with it. For each board, the last value that reaches it counts. A kernel
# or initramfs line replaces those files, and an included file could change anything.
BOOT_NEEDS = ("arm_64bit", "auto_initramfs")
BOOT_REFUSED = re.compile(r"(kernel|initramfs|include)[=\s]")
# The sections of config.txt that reach each board: before any filter, [all] and its own model.
BOARDS = {"Pi 3": ("", "all", "pi3", "pi3+"), "Pi 4": ("", "all", "pi4")}


def config_lines(root):
    """Each setting of config.txt, with the section that it sits in."""
    name = "boot/firmware/config.txt"
    text = read(root, name) if os.path.exists(os.path.join(root, name)) else ""
    section = ""
    for line in text.splitlines():
        line = line.split("#")[0].strip()
        if line.startswith("["):
            section = line.strip("[]").lower()
        elif line:
            yield section, line


def last_value(lines, key):
    values = [line.partition("=")[2].strip() for line in lines if line.partition("=")[0] == key]
    return values[-1] if values else None


def boot_problems(root):
    lines = list(config_lines(root))
    for board, sections in BOARDS.items():
        reached = [line for section, line in lines if section in sections]
        for key in BOOT_NEEDS:
            if last_value(reached, key) != "1":
                yield f"/boot/firmware/config.txt: {key} must end as 1 for the {board}"
        for line in filter(BOOT_REFUSED.match, reached):
            yield f"/boot/firmware/config.txt: {line} may change what the {board} boots"
    if not os.path.isfile(os.path.join(root, "boot/firmware/kernel8.img")):
        yield "/boot/firmware/kernel8.img: missing, and the Pi 3 and Pi 4 boot it"


GZIP_MAGIC = b"\x1f\x8b\x08"


def initramfs_text(path):
    """What the initramfs lists and holds. It is a raw cpio archive that may be followed by a gzip
    stream with the main archive, so the text of the file and of that stream count."""
    with open(path, "rb") as f:
        data = f.read()
    start = data.find(GZIP_MAGIC)
    while start != -1:
        try:
            return data + zlib.decompressobj(wbits=31).decompress(data[start:])
        except zlib.error:
            start = data.find(GZIP_MAGIC, start + 1)
    return data


def initramfs_problems(root):
    """initramfs8, the one that the Pi 3 and Pi 4 boot, must exist. Each initramfs must hold
    overlayroot, the overlay module and the data partition's scripts and every command they run, or
    the board boots without its root or its settings. It must not hold the analog driver."""
    paths = sorted(glob.glob(os.path.join(root, "boot/firmware/initramfs*")))
    if not os.path.isfile(os.path.join(root, "boot/firmware/initramfs8")):
        yield "/boot/firmware/initramfs8: missing, so the Pi 3 and Pi 4 boot without the overlay"
    for path in paths:
        name = f"/{os.path.relpath(path, root)}"
        text = initramfs_text(path)
        for part, marker in INITRAMFS_PARTS.items():
            if marker not in text:
                yield f"{name}: has no {part}"
        for command in INITRAMFS_COMMANDS:
            if b"bin/" + command.encode() + b"\0" not in text:
                yield f"{name}: has no {command}, which the data partition's scripts run"
        if INITRAMFS_REFUSED.search(text):
            yield f"{name}: holds the analog driver, which must load through the modprobe hook"


def module_problems(root):
    for path in sorted(glob.glob(release_file(root, "modules/*"))):
        kernel = os.path.basename(path)
        if not os.path.isdir(os.path.join(root, "lib/modules", kernel)):
            yield f"/lib/modules/{kernel}: the release has a driver for this kernel, the image none"


def main(root):
    checks = (
        account_problems,
        cloud_init_problems,
        settings_problems,
        sink_hook_problems,
        boot_problems,
        initramfs_problems,
        module_problems,
    )
    problems = [problem for check in checks for problem in check(root)]
    for problem in problems:
        print(problem)
    if not problems:
        print("appliance ok")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
