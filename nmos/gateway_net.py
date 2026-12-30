"""Checks for the IPv4 addresses that a request names."""

import ipaddress


def valid_ip(value):
    try:
        ip = ipaddress.IPv4Address(value)
    except ValueError:
        return False
    return str(ip) == value and not ip.is_unspecified and not ip.is_reserved


def is_multicast(value):
    return ipaddress.IPv4Address(value).is_multicast


def valid_port(value):
    return isinstance(value, int) and 1024 <= value <= 65534
