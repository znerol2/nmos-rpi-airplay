"""Reads and checks identity.env, the values that differ per gateway: the LAN address, the router,
the macvlan MAC, and the ID and names from the CPU serial. Every check that fails stops the program
with a message and exit status 2."""

import ipaddress
import os
import string
import sys

IDENTITY_KEYS = (
    "GATEWAY_LAN_IP",
    "GATEWAY_MAC",
    "GATEWAY_ID",
    "GATEWAY_NAME",
    "GATEWAY_AIRPLAY_NAME",
)


def fail(message):
    print(message, file=sys.stderr)
    sys.exit(2)


def read_identity(path):
    """The KEY=VALUE lines of identity.env. A value may stand in double quotes."""
    values = {}
    try:
        with open(path) as f:
            lines = f.read().splitlines()
    except OSError as e:
        fail(f"can't read {path}: {e.strerror}")
    for line in lines:
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        key, sep, value = line.partition("=")
        if not sep:
            fail(f"{path}: {line!r} is not KEY=VALUE")
        values[key.strip()] = value.strip().removeprefix('"').removesuffix('"')
    return values


def is_hex(text, length):
    return len(text) == length and all(c in string.hexdigits for c in text)


def check_names(path, values):
    mac = values["GATEWAY_MAC"].split(":")
    if len(mac) != 6 or not all(is_hex(part, 2) for part in mac):
        fail(f"{path}: GATEWAY_MAC {values['GATEWAY_MAC']} is not a MAC address")
    gateway_id = values["GATEWAY_ID"]
    if not is_hex(gateway_id, 6):
        fail(f"{path}: GATEWAY_ID {gateway_id} is not six hex digits")
    check_serial(path, values.get("GATEWAY_SERIAL"), gateway_id)
    if gateway_id not in values["GATEWAY_NAME"]:
        fail(f"{path}: GATEWAY_NAME {values['GATEWAY_NAME']} doesn't hold GATEWAY_ID {gateway_id}")
    # shairport.conf reads the name between quotes, so a quote, a backslash or a control character
    # would break it.
    name = values["GATEWAY_AIRPLAY_NAME"]
    if not name.isprintable() or '"' in name or "\\" in name:
        fail(f"{path}: GATEWAY_AIRPLAY_NAME {name!r} holds a quote, a backslash or a control code")


def check_serial(path, serial, gateway_id):
    """The whole CPU serial, which seeds the NMOS IDs, ends with the ID. An identity from before the
    serial was kept has none."""
    if serial is None:
        return
    if not (8 <= len(serial) <= 16 and is_hex(serial, len(serial)) and serial.endswith(gateway_id)):
        fail(f"{path}: GATEWAY_SERIAL {serial} is not 8 to 16 hex digits ending in GATEWAY_ID")


def check_addresses(path, values, prefix=24):
    """The LAN address and the router, and the multicast group, which follows the address. The
    router must be in the address's subnet of this prefix length."""
    for key in ("GATEWAY_LAN_IP", "GATEWAY_GW"):
        if not values.get(key):
            fail(f"{path}: {key} is missing")
    try:
        lan = ipaddress.IPv4Address(values["GATEWAY_LAN_IP"])
        router = ipaddress.IPv4Address(values["GATEWAY_GW"])
    except ValueError as e:
        fail(f"{path}: {e}")
    if router not in ipaddress.IPv4Network(f"{lan}/{prefix}", strict=False):
        fail(f"{path}: GATEWAY_GW {router} is outside {lan}/{prefix}")
    if router == lan:
        fail(f"{path}: GATEWAY_GW {router} is the gateway's own address")
    octets = str(lan).split(".")
    group = f"239.{octets[2]}.{octets[3]}.1"
    if values.setdefault("GATEWAY_GROUP", group) != group:
        fail(f"{path}: GATEWAY_GROUP {values['GATEWAY_GROUP']} differs from {group}")


def check_identity(path):
    """The identity, after every check that a later step relies on. In DHCP mode the address and
    the router stay unknown until with_lease."""
    values = read_identity(path)
    for key in IDENTITY_KEYS:
        if not values.get(key):
            fail(f"{path}: {key} is missing")
    check_names(path, values)
    values["MODE"] = "dhcp" if values["GATEWAY_LAN_IP"] == "dhcp" else "static"
    if values["MODE"] == "static":
        check_addresses(path, values)
    return values


def with_lease(identity, lease_path):
    """The identity of a DHCP gateway with the address and the router of its lease."""
    if not os.path.exists(lease_path):
        fail(f"no DHCP lease in {lease_path!r}: is aes67-dhcp.service running?")
    lease = read_identity(lease_path)
    identity = dict(identity, GATEWAY_LAN_IP=lease.get("GATEWAY_LAN_IP"))
    identity["GATEWAY_GW"] = lease.get("GATEWAY_GW")
    check_addresses(lease_path, identity, lease_prefix(lease_path, lease))
    return identity


def lease_prefix(path, lease):
    """The prefix length of the lease's subnet, 24 for a lease file that names none."""
    text = lease.get("GATEWAY_PREFIX", "24")
    if not (text.isdigit() and 1 <= int(text) <= 31):
        fail(f"{path}: GATEWAY_PREFIX {text} is not a prefix length from 1 to 31")
    return int(text)


def identity_variables(identity):
    variables = {
        "MODE": identity["MODE"],
        "MVMAC": identity["GATEWAY_MAC"],
        "GATEWAY_ID": identity["GATEWAY_ID"],
        "GATEWAY_NAME": identity["GATEWAY_NAME"],
        "AIRPLAY_NAME": identity["GATEWAY_AIRPLAY_NAME"],
    }
    if "GATEWAY_GROUP" in identity:  # the address is known
        variables |= {
            "LANIP": identity["GATEWAY_LAN_IP"],
            "GW": identity["GATEWAY_GW"],
            "GROUP": identity["GATEWAY_GROUP"],
        }
    return variables
