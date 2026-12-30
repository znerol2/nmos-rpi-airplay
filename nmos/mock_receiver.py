"""The mock receiver: the PATCH that changes it and the delay that a replacement shows."""

import ipaddress
import re
import time

from mock_state import args, lock, state, valid_ip


def receiver_source(body, sdp):
    """The sender to play, by the same rules as the adapter: (error, source)."""
    listed = []
    for line in re.findall(r"a=source-filter: *incl IN IP4 \S+ ([^\r\n]+)", sdp):
        listed += line.split()
    if len(listed) > 1:
        return "the SDP's source filter names more than one sender", None
    source = body.get("source_ip") or ""
    if source and listed and listed[0] != source:
        return f"source_ip {source} is not the sender {listed[0]} of the source filter", None
    return None, source or "".join(listed)


def activation_error(body, sdp):
    """Why an activation is refused before anything changes: (error, rtpmap match, address)."""
    if not isinstance(sdp, str) or not sdp:
        return "an activation needs the SDP", None, None
    rtpmap = re.search(r"a=rtpmap:(\d+) L24/48000/2\r?\n", sdp)
    if not rtpmap:
        return "the SDP is not L24/48000/2", None, None
    address = re.search(r"c=IN IP4 ([0-9.]+)", sdp)
    if not address or not valid_ip(address.group(1)):
        return "the SDP has no usable connection address", None, None
    port = body.get("port")
    if not isinstance(port, int) or not 1024 <= port <= 65534:
        return f"port {port!r} must be in 1024..65534", None, None
    return None, rtpmap, address.group(1)


def activate(body):
    sdp = body.get("sdp")
    error, rtpmap, address = activation_error(body, sdp)
    if error:
        return 400, {"error": error}
    group = body.get("multicast_ip") or (
        address if ipaddress.IPv4Address(address).is_multicast else ""
    )
    if body.get("interface_ip") != args.iface_ip:
        interface = body.get("interface_ip")
        return 400, {
            "error": f"interface_ip {interface!r} is not the media interface address {args.iface_ip}"
        }
    error, source = receiver_source(body, sdp)
    if error:
        return 400, {"error": error}
    state["receiver"].update(
        active=True,
        multicast_ip=group,
        source_ip=source,
        port=body["port"],
        interface_ip=args.iface_ip,
        payload_type=int(rtpmap.group(1)),
    )
    return None


def patch_receiver(body):
    r = state["receiver"]
    if state["fail"]["receiver"]:
        return 500, {"error": state["fail"]["receiver"]}
    if body.get("active"):
        refusal = activate(body)
        if refusal:
            return refusal
    else:
        r.update(active=False)
    return 200, {k: r[k] for k in ("active", "multicast_ip", "source_ip", "port", "interface_ip")}


def stop_receiver_for_a_while():
    """Shows no receiver for the time that /mock/slow set, and then the receiver as it was, so
    that the activation that follows starts from the old state."""
    with lock:
        seconds = state["slow"].pop("receiver", 0)
        before = state["receiver"]["active"]
        if seconds:
            state["receiver"]["active"] = False
    time.sleep(seconds)
    with lock:
        state["receiver"]["active"] = before
