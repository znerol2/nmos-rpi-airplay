"""A board for the tests of scripts/aes67-data.sh: a data partition on a loop device, and a root
that is an overlay with its changes in a tmpfs, as overlayroot makes it. The script runs with only
the initramfs's commands, from busybox or from the host, and tools in its shim folder come first."""

import os
import subprocess

from conftest import attach, run, toolset
from helpers import REPO

SCRIPT = os.path.join(REPO, "scripts", "aes67-data.sh")
DATA = "var/lib/aes67-data"
UIDS = {"setup": 990, "gateway": 991, "timesync": 0, "ssh": 0}
MODES = {"setup": 0o700, "gateway": 0o755, "timesync": 0o755, "ssh": 0o700}
BINDS = {
    "setup": "var/lib/aes67-setup",
    "gateway": "var/lib/aes67-gateway",
    "timesync": "var/lib/systemd/timesync",
}
PASSWD = (
    "root:x:0:0:root:/root:/bin/sh\n"
    "aes67-setup:x:990:990::/nonexistent:/usr/sbin/nologin\n"
    "aes67-gateway:x:991:991::/nonexistent:/usr/sbin/nologin\n"
)


def mount_table():
    """Each mount as its device, its mount point and its options."""
    with open("/proc/self/mounts") as f:
        return [(line.split()[0], line.split()[1], set(line.split()[3].split(","))) for line in f]


def mounts_under(folder):
    return [point for _, point, _ in mount_table() if point.startswith(str(folder))]


def unmount_all(folder):
    for mount_point in reversed(mounts_under(folder)):
        subprocess.run(["umount", mount_point], check=True)


class Board:
    """boot() mounts a fresh root and runs the script on it."""

    def __init__(self, base, tools="busybox"):
        self.base = base
        self.tools = base / "tools"
        self.shell = toolset(self.tools, tools)
        self.image = base / "data.img"
        subprocess.run(["mke2fs", "-q", "-t", "ext4", str(self.image), "8M"], check=True)
        self.device = attach(self.image)
        self.root = base / "root"
        self.flag = base / "aes67-data-failed"
        self.shims = base / "shims"
        self.shims.mkdir()
        (base / "lower" / "etc").mkdir(parents=True)
        (base / "lower" / "etc" / "passwd").write_text(PASSWD)

    def fill(self, staging):
        """Makes the partition again with the files of the staging folder, owners and links kept."""
        command = ["mke2fs", "-F", "-q", "-t", "ext4", "-d", str(staging), self.device]
        subprocess.run(command, check=True)

    def shim(self, tool, body):
        """A tool that runs body first, then the real tool."""
        real = self.tools / tool
        path = self.shims / tool
        path.write_text(f'#!/bin/sh\n{body}\nexec {real} "$@"\n')
        path.chmod(0o755)

    def boot(self, device=None):
        unmount_all(self.base)
        rw = self.base / "rw"
        for folder in (rw, self.root):
            folder.mkdir(exist_ok=True)
        subprocess.run(["mount", "-t", "tmpfs", "tmpfs", str(rw)], check=True)
        (rw / "upper").mkdir()
        (rw / "work").mkdir()
        layers = f"lowerdir={self.base}/lower,upperdir={rw}/upper,workdir={rw}/work"
        subprocess.run(
            ["mount", "-t", "overlay", "-o", layers, "overlay", str(self.root)], check=True
        )
        env = dict(os.environ, PATH=f"{self.shims}:{self.tools}")
        command = [*self.shell, SCRIPT, str(self.root), device or self.device, str(self.flag)]
        return run(*command, env=env)

    def path(self, name):
        return self.root / name

    def holds_nothing(self):
        """No mount of the partition or under the root but the root itself."""
        devices = [device for device, _, _ in mount_table()]
        return mounts_under(self.root) == [str(self.root)] and self.device not in devices

    def detach(self):
        unmount_all(self.base)
        subprocess.run(["losetup", "--detach", self.device], check=True)
