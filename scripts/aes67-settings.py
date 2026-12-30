#!/usr/bin/env python3
"""Reads and checks the gateway's identity and settings, and prints them as shell variables.

  aes67-settings.py identity CONFIG_DIR
  aes67-settings.py gateway CONFIG_DIR NODE_SETTINGS STATE_FILE [LEASE_FILE]
  aes67-settings.py ptp-domain CONFIG_DIR

CONFIG_DIR is /etc/aes67-gateway. identity.env holds the values that differ per gateway: the
LAN address, the router, the macvlan MAC, and the ID and names from the CPU serial. The LAN
address "dhcp" takes the address and the router from a lease. The MAC follows the serial in both
modes, so "identity" works before there is a lease. settings.json holds the node's settings and the
gateway's own aes67_* keys below. Neither holds a copy of the other. sink-defaults.json, which the
playbook writes, holds the sink keys that the board's analog driver was tested with. On a board
whose modprobe hook names the driver that loaded, sink-defaults-<driver>.json takes its place. A
key in settings.json overrides it, and the built-in default comes last.
"gateway" also writes NODE_SETTINGS, the node's settings for this run: settings.json with the
identity and the state file filled in. In DHCP mode it needs LEASE_FILE, which
aes67-dhcp.service writes. "ptp-domain" prints the PTP domain alone, for the programs that start
before the gateway.
A value that the gateway can't use stops it with a message that names it, and exit status 2.
"""

import json
import os
import re
import shlex
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from aes67_identity import check_identity, fail, identity_variables, with_lease

# The gateway's keys in settings.json: the shell variable, the default and the values it can use.
GATEWAY_SETTINGS = {
    "aes67_sender_ptime_us": ("TXPT", 1000, (1000, 250, 125)),
    "aes67_graph_quantum": ("QUANT", 480, range(32, 8193)),
    "aes67_receiver_latency_ms": ("RXLAT", 12, range(1, 1001)),
    "aes67_receiver_engine": ("RXENG", "c", ("stock", "c")),
    "aes67_clock_mode": ("CLOCKMODE", "strict", ("strict", "fallback")),
    "aes67_sink_periods": ("SINK_PERIODS", 2, range(2, 5)),
    "aes67_sink_period_size": ("SINK_PERIOD_SIZE", 480, range(32, 8193)),
    "aes67_sink_headroom": ("SINK_HEADROOM", 0, range(0, 8193)),
    "aes67_sink_tsched": ("SINK_TSCHED", False, (False, True)),
    "aes67_ptp_domain": ("PTPDOM", 127, range(0, 128)),
    "aes67_airplay_interface": ("AIRPLAY_IF", "", re.compile(r"[A-Za-z0-9_.-]{0,15}")),
}


def read_settings(path):
    try:
        with open(path) as f:
            settings = json.load(f)
    except OSError as e:
        fail(f"can't read {path}: {e.strerror}")
    except ValueError as e:
        fail(f"{path} is not valid JSON: {e}")
    if not isinstance(settings, dict):
        fail(f"{path} doesn't hold a JSON object")
    return settings


def usable(value, allowed):
    if isinstance(allowed, re.Pattern):
        return allowed.fullmatch(value) is not None
    return value in allowed


def check_value(key, value, origin):
    """The shell form of a gateway key's value, or a stop that names the key and its file."""
    _, default, allowed = GATEWAY_SETTINGS[key]
    if type(value) is not type(default) or not usable(value, allowed):
        fail(f"{origin}: {key} is {json.dumps(value)}, which the gateway can't use")
    return str(value).lower() if isinstance(value, bool) else str(value)


def gateway_variables(settings, path, tested, tested_path):
    variables = {}
    for key, (name, default, _) in GATEWAY_SETTINGS.items():
        if key in settings:
            value, origin = settings[key], path
        elif key in tested:
            value, origin = tested[key], tested_path
        else:
            value, origin = default, path
        variables[name] = check_value(key, value, origin)
    # The port of the Node API, as nmos-cpp chooses it: http_port fills in only a missing node_port.
    variables["NODE_PORT"] = str(settings.get("node_port") or settings.get("http_port", 3212))
    return variables


def ptp_domain(config):
    key = "aes67_ptp_domain"
    path = os.path.join(config, "settings.json")
    return check_value(key, read_settings(path).get(key, GATEWAY_SETTINGS[key][1]), path)


def node_settings(settings, identity, path, state_file):
    """settings.json with the identity and the state file. A key that already holds another value
    is a mismatch between the two files."""
    filled = {
        "aes67_id": identity["GATEWAY_ID"],
        "aes67_name": identity["GATEWAY_NAME"],
        "host_address": identity["GATEWAY_LAN_IP"],
        "host_addresses": [identity["GATEWAY_LAN_IP"]],
    }
    if "GATEWAY_SERIAL" in identity:
        filled["aes67_serial"] = identity["GATEWAY_SERIAL"]
    for key, value in filled.items():
        if settings.get(key, value) != value:
            fail(f"{path}: {key} is {json.dumps(settings[key])}, but identity.env gives {value}")
    return dict(settings, **filled, aes67_state_file=state_file)


def print_variables(variables):
    for name, value in variables.items():
        print(f"{name}={shlex.quote(value)}")


def tested_path(config):
    """The sink settings of the driver that the modprobe hook loaded, else sink-defaults.json."""
    try:
        with open(os.environ.get("AES67_SINK_LOADED", "/run/aes67-sink-driver")) as f:
            driver = f.read().strip()
    except OSError:
        driver = ""
    path = os.path.join(config, f"sink-defaults-{driver}.json")
    if driver in ("stock", "patched") and os.path.exists(path):
        return path
    return os.path.join(config, "sink-defaults.json")


def gateway(config, node_file, state_file, lease_file):
    identity = check_identity(os.path.join(config, "identity.env"))
    if identity["MODE"] == "dhcp":
        identity = with_lease(identity, lease_file)
    path = os.path.join(config, "settings.json")
    settings = read_settings(path)
    tested = tested_path(config)
    variables = gateway_variables(settings, path, read_settings(tested), tested)
    with open(node_file, "w") as f:
        json.dump(node_settings(settings, identity, path, state_file), f, indent=2)
    print_variables(identity_variables(identity) | variables)


def main(argv):
    if len(argv) == 3 and argv[1] == "identity":
        print_variables(identity_variables(check_identity(os.path.join(argv[2], "identity.env"))))
    elif len(argv) == 3 and argv[1] == "ptp-domain":
        print(ptp_domain(argv[2]))
    elif len(argv) in (5, 6) and argv[1] == "gateway":
        gateway(*argv[2:5], argv[5] if len(argv) == 6 else "")
    else:
        fail(__doc__)


if __name__ == "__main__":
    main(sys.argv)
