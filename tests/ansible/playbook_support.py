"""What the playbook tests share: the paths the playbooks write, and helpers that install a release
and read back what it left."""

import os

from release import KERNEL, make_release, run_playbook

HOME = "/opt/aes67-gateway"
PATCHED = f"/lib/modules/{KERNEL}/updates/snd-bcm2835.ko"
UNIT = "/etc/systemd/system/aes67-gateway.service"
# Replaces the rule of Raspberry Pi OS that sets the ondemand governor.
GOVERNOR_RULE = "/etc/udev/rules.d/60-ondemand-governor.rules"
TURBO_RULE = "/etc/udev/rules.d/70-aes67-smsc95xx-turbo-mode.rules"
ARP_SETTINGS = "/etc/sysctl.d/60-aes67-arp.conf"
TIMESYNCD = "/etc/systemd/system/systemd-timesyncd.service"
# Everything root runs or reads to set up the gateway.
ROOT_PATHS = (HOME, "/etc/aes67-gateway", "/etc/systemd/system", f"/lib/modules/{KERNEL}")


def install(board, label, host=None, **kwargs):
    """Installs a release. host adds variables to the board's inventory entry."""
    release = make_release(os.path.join(board.base, f"{label}.tar.gz"), label, **kwargs)
    return run_playbook(board.inventory(release, **(host or {})))


def identity_env():
    with open("/etc/aes67-gateway/identity.env") as f:
        return f.read()


def release_of(link):
    """The label of the release a link points to, from one of its programs."""
    with open(os.path.join(HOME, link, "bin/rtp_rx")) as f:
        return f.read().split("# ")[1].strip()


def unit_label():
    with open(UNIT) as f:
        return f.read().splitlines()[-1]
