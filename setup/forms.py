#!/usr/bin/env python3
"""Checks settings values, for the page's forms and for the saved file.

  python3 -I forms.py check FILE

The root step that applies the settings runs this on settings.json before it uses any value.
It exits 0 for a good file, and 1 with a message that names the first bad field.
"""

import base64
import ipaddress
import json
import re
import sys

# These values reach root-run templates and shairport-sync's configuration, where each of these
# characters can quote, escape or expand something.
REFUSED = set('"\\{}$`')
REQUIRED = ("country", "address")
# Each type of SSH key, and how many fields its key holds, the type's own name included.
SSH_KEY_TYPES = {
    "ssh-ed25519": 2,
    "ssh-rsa": 3,
    "ecdsa-sha2-nistp256": 3,
    "ecdsa-sha2-nistp384": 3,
    "ecdsa-sha2-nistp521": 3,
    "sk-ssh-ed25519@openssh.com": 3,
    "sk-ecdsa-sha2-nistp256@openssh.com": 4,
}
IPV4_EXAMPLES = {"ip": "192.0.2.10", "router": "192.0.2.1"}
NEEDS_WIFI_PASSWORD = "needs a Wi-Fi password."


class Invalid(ValueError):
    """A value that can't be used. Its text ends a sentence that starts with the field's name."""


def check_text(value):
    if type(value) is not str or not value:
        raise Invalid("must be text.")
    if any(not c.isprintable() or c in REFUSED for c in value):
        raise Invalid('must not hold control characters or any of " \\ { } $ `.')


def check_country(value):
    if type(value) is not str or not re.fullmatch("[A-Z]{2}", value):
        raise Invalid("must be two letters, such as GB.")


def check_ap_password(value):
    check_text(value)
    if not 8 <= len(value) <= 63 or not value.isascii():
        raise Invalid("must be 8 to 63 ASCII characters, or empty.")


def name_of_at_most(max_bytes):
    def check(value):
        check_text(value)
        if len(value.encode()) > max_bytes:
            raise Invalid(f"must be at most {max_bytes} bytes long; some letters take 2 to 4.")
        if not value.strip():
            raise Invalid("must hold more than spaces.")

    return check


def check_ssid(value):
    name_of_at_most(32)(value)
    # NetworkManager reads a name of digits and semicolons, such as 12;, as a list of bytes.
    if ";" in value:
        raise Invalid("must not hold a semicolon.")


def ipv4(value, key):
    # IPv4Address also takes a number, which the gateway's templates can't use.
    if type(value) is str:
        try:
            return ipaddress.IPv4Address(value)
        except ValueError:
            pass
    example = IPV4_EXAMPLES[key]
    raise Invalid(f"must be four numbers from 0 to 255 with dots, such as {example}.")


def check_router(router, ip):
    # The gateway puts its address in a /24, and its default route needs the router in it.
    if router == ip or router not in ipaddress.IPv4Network(f"{ip}/24", strict=False):
        raise Invalid("must differ from the address and share its first three numbers.")


def check_address(value):
    if value == "dhcp":
        return
    if type(value) is not dict or set(value) != {"ip", "router"}:
        raise Invalid('must be "dhcp" or an IP address and a router.')
    ip = ipv4(value["ip"], "ip")
    check_router(ipv4(value["router"], "router"), ip)


def check_registry_url(value):
    match = type(value) is str and re.fullmatch("http://[A-Za-z0-9.-]+:([0-9]{1,5})", value)
    if not match or not 1 <= int(match[1]) <= 65535:
        raise Invalid("must look like http://host:port, such as http://192.0.2.5:8010.")


def check_ssh_key(value):
    """One OpenSSH public key line: type, base64 key and an optional comment. A line that starts
    with options, such as command=, has no known type first."""
    check_text(value)
    parts = value.split(" ", 2)
    if len(parts) < 2 or parts[0] not in SSH_KEY_TYPES:
        raise Invalid("must be one public key line, such as ssh-ed25519 AAAA… name.")
    try:
        blob = base64.b64decode(parts[1], validate=True)
    # binascii.Error for bad base64, and a plain ValueError for a character outside ASCII.
    except ValueError:
        raise Invalid("holds a key that isn't base64.") from None
    name, *fields = ssh_key_fields(blob)
    if name != parts[0].encode():
        raise Invalid(f"holds a key that isn't {parts[0]}.")
    is_whole = all(fields) and len(fields) + 1 == SSH_KEY_TYPES[parts[0]]
    if not is_whole or ("ed25519" in parts[0] and len(fields[0]) != 32):
        raise Invalid("holds a key that isn't complete.")


def ssh_key_fields(blob):
    """The fields of a key, each stored after its length in 4 bytes. A field that ends early
    comes back empty."""
    fields = []
    while blob or not fields:
        length = int.from_bytes(blob[:4], "big")
        field = blob[4 : 4 + length]
        fields.append(field if len(field) == length else b"")
        blob = blob[4 + length :]
    return fields


def check_ptp_domain(value):
    if type(value) is not int or not 0 <= value <= 127:
        raise Invalid("must be a number from 0 to 127.")


def one_of(*allowed):
    def check(value):
        # True == 1 in Python, so the type must match as well.
        if type(value) is not type(allowed[0]) or value not in allowed:
            raise Invalid("must be one of the listed choices.")

    return check


CHECKS = {
    "country": check_country,
    "ap_password": check_ap_password,
    "address": check_address,
    "ssid": check_ssid,
    "airplay_name": name_of_at_most(63),
    "nmos_label": name_of_at_most(63),
    "registry_url": check_registry_url,
    "ptp_domain": check_ptp_domain,
    "ptime_us": one_of(1000, 125),
    "clock_mode": one_of("strict", "fallback"),
    "internet": one_of(False, True),
    "airplay_on_ethernet": one_of(False, True),
    "ssh_key": check_ssh_key,
}


def check(settings):
    """Raises ValueError, naming the key, unless every key is known and every value can be used.
    The form's own fields, such as the page password, are unknown keys here."""
    if type(settings) is not dict:
        raise ValueError("settings must be a JSON object.")
    for key in REQUIRED:
        if key not in settings:
            raise ValueError(f"{key} is missing.")
    for key, value in settings.items():
        if key not in CHECKS:
            raise ValueError(f"{key} is not a setting.")
        try:
            CHECKS[key](value)
        except Invalid as error:
            raise ValueError(f"{key} {error}") from None
    if settings.get("internet") and "ap_password" not in settings:
        raise ValueError(f"Internet through Ethernet {NEEDS_WIFI_PASSWORD}")


def main(argv):
    if len(argv) != 3 or argv[1] != "check":
        sys.exit(__doc__)
    try:
        with open(argv[2], encoding="utf-8") as f:
            check(json.load(f))
    except (OSError, ValueError) as error:
        print(f"{argv[2]}: {error}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main(sys.argv)
