"""The initramfs hook that leaves the analog driver out: on a folder laid out as mkinitramfs fills
it, it removes the stock and the compressed driver and keeps every other module."""

import os
import subprocess

from helpers import REPO

HOOK = os.path.join(REPO, "ansible", "roles", "appliance", "files", "aes67-sink-hook.sh")
MODULES = "usr/lib/modules/6.12.0-test-v8/kernel"
DRIVERS = ("sound/arm/bcm2835/snd-bcm2835.ko", "sound/arm/bcm2835/snd-bcm2835.ko.xz")
KEPT = ("fs/overlayfs/overlay.ko", "sound/core/snd-pcm.ko")


def test_the_hook_removes_the_analog_driver_and_keeps_the_other_modules(tmp_path):
    for name in DRIVERS + KEPT:
        path = tmp_path / MODULES / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"")
    env = dict(os.environ, DESTDIR=str(tmp_path))
    subprocess.run(["sh", HOOK], env=env, check=True)
    assert [name for name in DRIVERS if (tmp_path / MODULES / name).exists()] == []
    assert all((tmp_path / MODULES / name).exists() for name in KEPT)
