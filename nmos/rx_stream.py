"""Checks what a receiver activation asks for: its SDP, its ports and the sender to play."""

import re

from adapter_state import args, log, ptp, state_lock
from gateway_net import is_multicast, valid_ip, valid_port
from rx_launch import rx_engine
from source_filter import filter_sender, has_filter

PTIMES_MS = (1.0, 0.125)


def connection(sdp):
    """(error, address): the SDP's connection address, which has to be a multicast group."""
    c = re.search(r"c=IN IP4 ([0-9.]+)", sdp)
    if not c or not valid_ip(c.group(1)):
        return "the SDP has no usable connection address", None
    if not is_multicast(c.group(1)):
        return "unicast streams are not supported by this receiver", None
    return None, c.group(1)


def packet_time(sdp):
    """(error, packet time in ms). Without a=ptime the packet time is 1 ms."""
    found = re.search(r"a=ptime:(\S*)", sdp)
    text = found.group(1) if found else "1"
    valid = re.fullmatch(r"[0-9]+(\.[0-9]+)?", text)
    ptime_ms = float(text) if valid else None
    if ptime_ms is None or not any(abs(ptime_ms - ok) < 1e-6 for ok in PTIMES_MS):
        return f"packet time {text} ms is not supported (1 ms and 0.125 ms only)", None
    return None, ptime_ms


def clock_error(sdp):
    """Why the SDP names another grandmaster or domain than this device follows, or None."""
    ref = re.search(r"a=ts-refclk:ptp=IEEE1588-2008:([0-9A-Fa-f-]+)(?::(\d+))?", sdp)
    if not ref:
        if re.search(r"a=ts-refclk:", sdp):
            log(
                "receiver: the SDP names a clock that is not PTP IEEE1588-2008; "
                "accepted without a comparison"
            )
        return None
    named = ref.group(1).upper()
    with state_lock:
        ours = ptp["clock"]["gmid"].upper()
    if not ours:
        return "the SDP names a PTP clock but this device has no PTP lock to compare"
    if named != ours or (ref.group(2) and int(ref.group(2)) != args.domain):
        return (
            f"the SDP names grandmaster {named} domain {ref.group(2)}; "
            f"this device follows {ours} domain {args.domain}"
        )
    return None


def sdp_check(sdp):
    """Returns (error, details). The receiver takes L24, 48 kHz, 2 channels, multicast, with 1 ms
    or 0.125 ms packets."""
    rtpmap = re.search(r"a=rtpmap:(\d+) (\w+)/(\d+)/(\d+)", sdp)
    if not rtpmap or rtpmap.group(2, 3, 4) != ("L24", "48000", "2"):
        return "the SDP is not L24/48000/2 (this receiver takes only that)", None
    error, group = connection(sdp)
    if error:
        return error, None
    error, ptime_ms = packet_time(sdp)
    error = error or clock_error(sdp)
    if error:
        return error, None
    return None, {"multicast_ip": group, "ptime_ms": ptime_ms, "payload_type": int(rtpmap[1])}


def rx_source(body, sdp, sdp_group, group):
    """The one sender to play: source_ip from the body, or the sender that the SDP's source
    filter names. Empty means any sender. Returns (error, source)."""
    error, in_filter = filter_sender(sdp, sdp_group, group)
    if error:
        return error, None
    source = body.get("source_ip") or ""
    if source and in_filter and source != in_filter:
        return f"source_ip {source} is not the sender {in_filter} of the source filter", None
    source = source or in_filter
    if source and (not valid_ip(source) or is_multicast(source)):
        return f"source_ip {source!r} is not a sender address", None
    return None, source


def stock_source_error(source, sdp):
    """The stock engine plays every sender on the group, so it can't keep a source filter, in
    whatever form the SDP states it."""
    filtered = source or has_filter(sdp) and "the SDP's source filter"
    if filtered and rx_engine() == "stock":
        return f"the stock receiver can't filter by source ({filtered}); use the C receiver"
    return None


def request_error(body):
    """Why the port or the interface of an activation is wrong, or None."""
    if not valid_port(body.get("port")):
        return f"port {body.get('port')!r} must be in 1024..65534"
    interface = body.get("interface_ip")
    if interface != args.iface_ip:
        return f"interface_ip {interface!r} is not the media interface address {args.iface_ip}"
    return None


def rx_stream(body):
    """The stream that an activation asks for, checked before anything stops: (error, stream)."""
    sdp = body.get("sdp")
    if not isinstance(sdp, str) or not sdp:
        return "an activation needs the SDP", None
    error, details = sdp_check(sdp)
    error = error or request_error(body)
    if error:
        return error, None
    group = body.get("multicast_ip") or details["multicast_ip"]
    if not valid_ip(group) or not is_multicast(group):
        return f"multicast_ip {group!r} is not a multicast address", None
    error = stock_source_error(body.get("source_ip") or "", sdp)
    if not error:
        error, source = rx_source(body, sdp, details["multicast_ip"], group)
    if error:
        return error, None
    return None, dict(details, multicast_ip=group, source_ip=source, port=body["port"])
