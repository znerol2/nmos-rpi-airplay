"""Reads the gateway's state for the status file: its units, adapter, ptp4l and run files.

Each function returns the keys it read, grouped as in the status file, or raises.
"""

import json
import subprocess
import urllib.request

PTP_SOCKET = "/run/aes67-ptp/ptp4l.ro.sock"
# pmc prints a TimeInterval in ns, scaled down by 2^16. ptp4l reports the lowest one, -2^63,
# until it has measured a value.
NOT_MEASURED_NS = -(2**47)
# The adapter's fields that the status file shows, under the same names. The packet totals give
# the writer its packet rates.
ADAPTER_KEYS = {
    "ptp": ["state", "gmid"],
    "sender": (
        "enabled active clock clock_mode src_ip dst_ip dst_port ptime_us send_errors underflow"
        " ratio_ppm packets"
    ).split(),
    "receiver": "active source_ip multicast_ip port lost under corr_ppm packets".split(),
    "route": ["applied"],
}


def units(timeout):
    command = ["systemctl", "is-active", "aes67-gateway.service", "aes67-airplay.service"]
    # is-active exits nonzero when a unit isn't active; its output still names each state.
    result = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
    states = result.stdout.split()
    if len(states) != 2:
        raise ValueError(f"systemctl exited with {result.returncode}: {result.stderr.strip()}")
    gateway, airplay = states
    return {"gateway": {"unit": gateway}, "airplay": {"unit": airplay}}


def adapter(url, timeout):
    with urllib.request.urlopen(url, timeout=timeout) as reply:
        status = json.load(reply)
    return {group: adapter_group(status, group, keys) for group, keys in ADAPTER_KEYS.items()}


def adapter_group(status, group, keys):
    """The keys of one group of the adapter's reply. The writer computes with the packet totals,
    so those must be whole numbers or null."""
    if not isinstance(status, dict) or not isinstance(status.get(group), dict):
        raise ValueError(f"the adapter's reply has no {group} object")
    values = {key: status[group][key] for key in keys}
    total = values.get("packets")
    if isinstance(total, bool) or not isinstance(total, (int, type(None))):
        raise ValueError(f"{group} packets is {total!r}, not a whole number")
    return values


def ptp_port(pmc, domain, client_socket, timeout):
    """Asks ptp4l itself, because the adapter starts only once the clock is ready."""
    command = [pmc, "-u", "-b", "0", "-d", str(domain), "-s", PTP_SOCKET, "-i", client_socket]
    command += ["GET CURRENT_DATA_SET", "GET PORT_DATA_SET"]
    result = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=True)
    fields = {}
    for line in result.stdout.splitlines():
        name, _, value = line.strip().partition(" ")
        fields[name] = value.strip()
    return {
        "ptp": {
            "port_state": fields["portState"],
            "offset_ns": nanoseconds(fields["offsetFromMaster"]),
            "mean_path_delay_ns": nanoseconds(fields["meanPathDelay"]),
        }
    }


def nanoseconds(text):
    value = round(float(text))
    return None if value == NOT_MEASURED_NS else value


def airplay(run_folder):
    """The play state that shairport-sync's hooks record. No file means nothing played yet."""
    try:
        with open(f"{run_folder}/airplay-state", "rb") as f:
            text = f.read().decode("utf-8", "replace")
    except FileNotFoundError:
        return {"airplay": {"state": "idle", "client": ""}}
    fields = {}
    for line in text.splitlines():
        name, _, value = line.partition("=")
        fields[name] = value
    # The sender chooses its own name, so only printable characters reach the page.
    client = "".join(c for c in fields["name"] if c.isprintable())
    return {"airplay": {"state": fields["state"], "client": client}}


def registry(run_folder):
    """The registry the NMOS node registered at, or "" while it isn't registered."""
    with open(f"{run_folder}/nmos-registration") as f:
        return {"nmos": {"registry": f.read().strip()}}


def airplay_volume(run_folder):
    """The AirPlay volume in dB that shairport-sync last set, or null before a sender sets one."""
    try:
        with open(f"{run_folder}/airplay-volume") as f:
            text = f.read()
    except FileNotFoundError:
        return {"airplay": {"volume_db": None}}
    name, _, value = text.strip().partition("=")
    if name != "volume_db":
        raise ValueError(f"unexpected line {text.strip()!r}")
    return {"airplay": {"volume_db": float(value)}}
