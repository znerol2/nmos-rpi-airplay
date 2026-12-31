"""The board of a test: the boot partition, the device tree, the data partition and the page's and
the gateway's folders in the test's temporary folder, and the inventory that points the playbooks
at them."""

import json
import os

from fake_board import write
from helpers import list_partitions

PI4 = "Raspberry Pi 4 Model B Rev 1.5"
PI3 = "Raspberry Pi 3 Model B Rev 1.2"
# What the base image's boot partition looks like.
CMDLINE = "console=tty1 root=PARTUUID=1234abcd-02 rootfstype=ext4 fsck.repair=yes rootwait resize\n"


class Board:
    def __init__(self, base):
        self.base = base
        self.boot = os.path.join(base, "boot")
        self.setup_state = os.path.join(base, "setup")
        self.apply_run = os.path.join(base, "run")
        self.gateway_state = os.path.join(base, "gateway")
        # The mounted data partition's folder, the partition itself as a file, the file where the
        # initramfs names it, the flag that the initramfs leaves when it can't mount it, and a
        # mount table.
        self.data = os.path.join(base, "data")
        self.data_device = os.path.join(base, "data.img")
        self.data_device_file = os.path.join(base, "aes67-data-device")
        self.data_flag = os.path.join(base, "aes67-data-failed")
        self.mounts = os.path.join(base, "mounts")
        write(self.data_device_file, self.data_device + "\n")
        write(self.mounts, "/dev/mmcblk0p2 / ext4 ro 0 0\n")
        write(os.path.join(self.boot, "cmdline.txt"), CMDLINE)
        # The kernel's own command line and its list of partitions, with one card.
        self.cmdline = os.path.join(base, "cmdline")
        self.block = os.path.join(base, "block")
        write(self.cmdline, CMDLINE)
        self.attach_card("mmcblk0p")
        write(os.path.join(self.boot, "user-data"), "#cloud-config\n")
        write(os.path.join(base, "etc", "initramfs-tools", "initramfs.conf"), "MODULES=dep\n")
        write(os.path.join(self.apply_run, "hash"), "hash-one\n")
        for folder in ("state", "setup", "gateway", "data"):
            os.makedirs(os.path.join(base, folder))
        self.tree = os.path.join(base, "device-tree")
        os.makedirs(self.tree)
        self.model(PI4)
        with open(os.path.join(self.tree, "serial-number"), "w") as f:
            f.write("10000000a1b2c3d4\0")
        # The container's own /etc/hostname and /etc/hosts are mounts that can't be replaced.
        self.etc = os.path.join(base, "etc")
        write(os.path.join(self.etc, "hosts"), "127.0.0.1\tlocalhost\n127.0.1.1\trpi4-airplay\n")

    def attach_card(self, disk):
        """A card from the same image: the kernel lists its partitions with the root's ID."""
        list_partitions(self.block, {f"{disk}{n}": f"1234abcd-0{n}" for n in (1, 2, 3)})

    def model(self, name):
        with open(os.path.join(self.tree, "model"), "w") as f:
            f.write(name + "\0")

    def inventory(self, release, **extra):
        """Writes an inventory for this container with the given release tarball. An extra
        variable that is None is left out."""
        host = {
            "ansible_connection": "local",
            "ansible_python_interpreter": "/usr/bin/python3",
            "ansible_become": False,
            "gateway_release": release,
            "gateway_lan_ip": "192.0.2.21",
            "gateway_router": "192.0.2.254",
            "aes67_device_tree": self.tree,
            "aes67_etc": self.etc,
            "aes67_boot": self.boot,
            "aes67_setup_state": self.setup_state,
            "aes67_apply_run": self.apply_run,
            "aes67_apply_state": os.path.join(self.base, "state"),
            "aes67_gateway_state": self.gateway_state,
            "aes67_data": self.data,
            "aes67_data_device_file": self.data_device_file,
            "aes67_mounts": self.mounts,
            "aes67_data_flag": self.data_flag,
            "aes67_cmdline": self.cmdline,
            "aes67_block": self.block,
            "aes67_overlay_packages": [],
            **extra,
        }
        path = os.path.join(self.base, "inventory.json")
        host = {name: value for name, value in host.items() if value is not None}
        with open(path, "w") as f:
            json.dump({"all": {"hosts": {"board": host}}}, f)
        return path

    def page(self, **settings):
        """Saves the setup page's settings, as the page does: the three required fields, then the
        others."""
        saved = {"country": "GB", "ap_password": "pass-for-the-ap", "address": "dhcp", **settings}
        write(os.path.join(self.setup_state, "settings.json"), json.dumps(saved))
        write(os.path.join(self.setup_state, "password"), "not-a-real-hash\n")

    def settings(self, extra):
        """Adds keys to the board's settings file, as an operator would."""
        path = "/etc/aes67-gateway/settings.json"
        with open(path) as f:
            settings = json.load(f)
        with open(path, "w") as f:
            json.dump(dict(settings, **extra), f)
