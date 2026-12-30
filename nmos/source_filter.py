"""Reads the SDP's source filter lines (RFC 4570) into the one sender that the C receiver plays."""

import re

from gateway_net import is_multicast, valid_ip

LINE = re.compile(r"^a=source-filter:(.*)$", re.MULTILINE)


def line_sender(fields, sdp_group, group):
    """(error, sender) of one line's fields: <mode> <net> <addrtype> <dest> <src>..."""
    text = " ".join(fields)
    if fields[:3] != ["incl", "IN", "IP4"]:
        return f"the SDP's source filter {text!r} is not 'incl IN IP4', the only form", None
    if len(fields) < 5:
        return f"the SDP's source filter {text!r} names no sender", None
    destination = fields[3]
    if destination != "*" and (destination != sdp_group or destination != group):
        return f"the SDP's source filter is for {destination!r}, not the group {group}", None
    if len(fields) > 5:
        return f"the SDP's source filter names more than one sender: {' '.join(fields[4:])}", None
    if not valid_ip(fields[4]) or is_multicast(fields[4]):
        return f"the SDP's source filter sender {fields[4]!r} is not a unicast IPv4 address", None
    return None, fields[4]


def filter_sender(sdp, sdp_group, group):
    """(error, sender): the one sender that the filter lines name, or "" when there are none.
    The C receiver plays one sender, so lines that name different senders are refused."""
    senders = set()
    for line in LINE.findall(sdp):
        error, sender = line_sender(line.split(), sdp_group, group)
        if error:
            return error, None
        senders.add(sender)
    if len(senders) > 1:
        names = " ".join(sorted(senders))
        return f"the SDP's source filter names more than one sender: {names}", None
    return None, "".join(senders)


def has_filter(sdp):
    return LINE.search(sdp) is not None
