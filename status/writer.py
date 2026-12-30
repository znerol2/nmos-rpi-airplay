#!/usr/bin/env python3
"""Writes the gateway's status for the settings page to /run/aes67-status/status.json every 5 s.

aes67-status.service runs it in the gateway's network namespace. The defaults are the board's
paths. A source that fails leaves its keys null for that cycle.
"""

import argparse
import collections
import json
import os
import subprocess
import sys
import tempfile
import time

import board_sources
import gateway_sources

SETTINGS_SCRIPT = os.path.join(os.path.dirname(__file__), "..", "scripts", "aes67-settings.py")
PERIOD_S = 5
DEADLINE_S = 3
# Each of these means that one source failed, not the writer.
SOURCE_FAILURES = (OSError, ValueError, LookupError, subprocess.SubprocessError)
# The groups and keys of the status file.
LAYOUT = {
    "gateway": ["unit"],
    "airplay": "unit state client volume_db".split(),
    "ptp": "state gmid domain port_state offset_ns mean_path_delay_ns offset_history_ns".split(),
    "sender": (
        "enabled active clock clock_mode src_ip dst_ip dst_port ptime_us packets_per_s"
        " send_errors underflow ratio_ppm"
    ).split(),
    "receiver": "active source_ip multicast_ip port packets_per_s lost under corr_ppm".split(),
    "route": ["applied"],
    "nmos": ["registry"],
    "board": ["eth_speed_mbps", "temperature_c"],
}


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="/run/aes67-status", help="the folder of status.json")
    parser.add_argument("--config", default="/etc/aes67-gateway")
    parser.add_argument("--adapter", default="http://127.0.0.1:8090/api/v1/status")
    parser.add_argument("--pmc", default="/opt/aes67-gateway/current/root/usr/sbin/pmc")
    parser.add_argument("--gateway-run", default="/run/aes67-gateway")
    parser.add_argument("--sys", default="/sys")
    return parser.parse_args(argv)


def new_memory():
    """What the writer keeps between cycles. A restart starts it empty."""
    return {"offsets": collections.deque(maxlen=60), "totals": {}, "failing": set()}


def boottime():
    # ptp4l steps the wall clock, so ages and rates count from boot.
    return time.clock_gettime(time.CLOCK_BOOTTIME)


def empty_status():
    status = {"schema": 1, "written_boottime_s": None}
    status.update({group: dict.fromkeys(keys) for group, keys in LAYOUT.items()})
    return status


def source_readers(args, domain, left):
    """Each source's name and the call that reads it. A command or request gets the time that
    `left` says is left of the cycle's deadline."""
    pmc_socket = f"{args.out}/ptp/pmc.sock"
    return {
        "adapter": lambda: gateway_sources.adapter(args.adapter, left()),
        "systemd": lambda: gateway_sources.units(left()),
        "ptp4l": lambda: gateway_sources.ptp_port(args.pmc, domain, pmc_socket, left()),
        "AirPlay state": lambda: gateway_sources.airplay(args.gateway_run),
        "AirPlay volume": lambda: gateway_sources.airplay_volume(args.gateway_run),
        "NMOS registration": lambda: gateway_sources.registry(args.gateway_run),
        "link speed": lambda: board_sources.eth_speed(args.sys),
        "temperature": lambda: board_sources.temperature(args.sys),
    }


def read_sources(args, domain, failing):
    """Reads each source into a status. A source that starts past the deadline fails at once."""
    deadline = time.monotonic() + DEADLINE_S
    status = empty_status()
    for name, read in source_readers(args, domain, lambda: deadline - time.monotonic()).items():
        try:
            values = read()
        except SOURCE_FAILURES as error:
            if name not in failing:
                print(f"{name}: {error}", file=sys.stderr, flush=True)
                failing.add(name)
            continue
        if name in failing:
            print(f"{name}: reads again", file=sys.stderr, flush=True)
            failing.discard(name)
        for group, fields in values.items():
            status[group].update(fields)
    return status


def packet_rate(totals, group, total, now):
    """Packets per second since the last cycle, when both cycles read a total and it didn't
    drop, as it does when the sender or receiver starts again."""
    last_total, last_time = totals.get(group, (None, None))
    totals[group] = (total, now)
    if total is None or last_total is None or total < last_total:
        return None
    return round((total - last_total) / (now - last_time), 1)


def write(folder, status):
    """Writes beside the file and renames, so the page reads the whole file or the last one."""
    fd, temporary = tempfile.mkstemp(dir=folder, prefix=".status.")
    with os.fdopen(fd, "w") as f:
        json.dump(status, f)
    os.chmod(temporary, 0o644)
    os.replace(temporary, f"{folder}/status.json")


def cycle(args, domain, memory):
    # The adapter is read first, so the cycle's start times its packet totals.
    now = boottime()
    status = read_sources(args, domain, memory["failing"])
    status["ptp"]["domain"] = domain
    memory["offsets"].append(status["ptp"]["offset_ns"])
    status["ptp"]["offset_history_ns"] = list(memory["offsets"])
    for group in ("sender", "receiver"):
        total = status[group].pop("packets", None)
        status[group]["packets_per_s"] = packet_rate(memory["totals"], group, total, now)
    status["written_boottime_s"] = round(boottime(), 1)
    write(args.out, status)


def read_domain(config):
    command = [sys.executable, "-IB", SETTINGS_SCRIPT, "ptp-domain", config]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode:
        sys.exit(f"can't read the PTP domain: {result.stderr.strip()}")
    return int(result.stdout)


def main(argv=None):
    args = parse_args(argv)
    domain = read_domain(args.config)
    # pmc's socket goes here. ptp4l answers into it, and the writer's own group is ptp4l's.
    os.makedirs(f"{args.out}/ptp", mode=0o750, exist_ok=True)
    memory = new_memory()
    while True:
        started = time.monotonic()
        cycle(args, domain, memory)
        time.sleep(max(0, started + PERIOD_S - time.monotonic()))


if __name__ == "__main__":
    main()
