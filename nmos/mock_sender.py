"""The mock sender: its SDP, the PATCH that changes it and the test control that stops it."""

import ipaddress

from mock_state import SRC_MAC, args, state, valid_ip


def clock_lines(s, ptp):
    """The published clock, also in holdover and while invalid, unless the sender runs on its own."""
    if s["clock"] == "internal":
        return [f"a=ts-refclk:localmac={SRC_MAC}", "a=mediaclk:direct=0"]
    if ptp["gmid"]:
        return [
            f"a=ts-refclk:ptp=IEEE1588-2008:{ptp['gmid']}:{ptp['domain']}",
            "a=mediaclk:direct=0",
        ]
    return []


def sender_sdp(s, ptp):
    # The connection line sits in the media section, as nmos-cpp does and as the AMWA tests expect.
    multicast = ipaddress.IPv4Address(s["dst_ip"]).is_multicast
    lines = [
        "v=0",
        f"o=- 1796393001 1796393001 IN IP4 {s['src_ip']}",
        "s=AirPlay AES67 mock",
        "i=2 channels: L, R",
        "t=0 0",
        f"m=audio {s['dst_port']} RTP/AVP 97",
        f"c=IN IP4 {s['dst_ip']}" + ("/32" if multicast else ""),
        "a=rtpmap:97 L24/48000/2",
        "a=ptime:1",
        f"a=source-filter: incl IN IP4 {s['dst_ip']} {s['src_ip']}",
        "a=sendonly",
    ]
    return "\r\n".join(lines + clock_lines(s, ptp)) + "\r\n"


def destination_error(body):
    """Why a destination in the body is no use, or None."""
    if "dst_ip" in body:
        if not isinstance(body["dst_ip"], str) or not valid_ip(body["dst_ip"]):
            return f"dst_ip {body['dst_ip']!r} is not a usable IPv4 destination"
    if "dst_port" in body:
        p = body["dst_port"]
        if not isinstance(p, int) or not 1024 <= p <= 65534:
            return f"dst_port {p!r} must be in 1024..65534"
    if "src_ip" in body and body["src_ip"] != args.iface_ip:
        return f"src_ip {body['src_ip']!r} is not the media interface address {args.iface_ip}"
    return None


def start_error(s):
    """Why the sender can't start now, as (status, error), or None."""
    ptp = state["ptp"]
    if ptp["state"] != "valid":
        return 409, {"error": f"the PTP clock is not valid ({ptp['state']})"}
    if s["active"] and s["utc_offset"] != ptp["utc_offset"]:
        return 500, {"error": "the sender refuses another UTC offset while it sends"}
    return None


def patch_sender(body):
    s = state["sender"]
    if state["fail"]["sender"]:
        return 500, {"error": state["fail"]["sender"]}
    error = destination_error(body)
    if error:
        return 400, {"error": error}
    new = dict(s, **{k: body[k] for k in ("dst_ip", "dst_port", "src_ip") if k in body})
    if body.get("active"):
        refusal = start_error(s)
        if refusal:
            return refusal
        new.update(
            utc_offset=state["ptp"]["utc_offset"], clock_generation=state["ptp"]["generation"]
        )
    if "active" in body:
        new["active"] = new["enabled"] = bool(body["active"])
    state["sender"] = new
    return 200, {k: new[k] for k in ("active", "dst_ip", "dst_port", "src_ip", "src_port")}


def set_sender(body):
    """Applies a /mock/sender change. The activation stays, as it does for a clock-driven stop."""
    s = state["sender"]
    if body.get("clock", "ptp") not in ("ptp", "internal"):
        return 400, {"error": f"clock {body['clock']!r} is not one of ptp, internal"}
    if "sending" in body:
        s["active"] = bool(body["sending"])
    s["clock"] = body.get("clock", s["clock"])
    # A real sender binds a new socket at each start, so its port differs after a restart.
    s["src_port"] = body.get("src_port", s["src_port"])
    return 200, s
