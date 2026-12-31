"""Shared test helpers: the repository path, a free local port and a fake list of partitions."""

import os
import socket

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)


def free_port(kind=socket.SOCK_STREAM):
    s = socket.socket(socket.AF_INET, kind)
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


def list_partitions(folder, partitions):
    """Fills a fake /sys/class/block: each device by its kernel name and its PARTUUID, or None for
    one that isn't a partition."""
    for name, partuuid in partitions.items():
        lines = f"DEVNAME={name}\n" + (f"PARTUUID={partuuid}\n" if partuuid else "DEVTYPE=disk\n")
        os.makedirs(os.path.join(folder, name), exist_ok=True)
        with open(os.path.join(folder, name, "uevent"), "w") as f:
            f.write(lines)
