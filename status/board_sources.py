"""Reads the board's Ethernet link speed and temperature from sysfs for the status file."""

import os


def eth_speed(sys_folder):
    """The speed of ptpmv0, which a macvlan reports from its parent, or of eth0 without it."""
    net = f"{sys_folder}/class/net"
    link = "ptpmv0" if os.path.exists(f"{net}/ptpmv0") else "eth0"
    # A link that is down reads -1, and 0 means no link either. A read error fails the source.
    with open(f"{net}/{link}/speed") as f:
        speed = int(f.read())
    return {"board": {"eth_speed_mbps": max(speed, 0)}}


def temperature(sys_folder):
    with open(f"{sys_folder}/class/thermal/thermal_zone0/temp") as f:
        millidegrees = int(f.read())
    return {"board": {"temperature_c": round(millidegrees / 1000, 1)}}
