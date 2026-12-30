"""The SDP that the sender publishes, as ST 2110-10 and ST 2110-30 describe it."""

import time

from adapter_state import args, sender
from gateway_net import is_multicast

SESSION_ID = 1796393001
_last = {"body": None, "version": int(time.time())}


def refclk_line(clock):
    """The ts-refclk line: the PTP clock passed in, or with None the sender's own clock, which
    the MAC address names (localmac). Without --src-mac there is no line then."""
    if clock:
        return f"a=ts-refclk:ptp=IEEE1588-2008:{clock['gmid']}:{clock['domain']}"
    if args.src_mac:
        return "a=ts-refclk:localmac=" + args.src_mac.upper().replace(":", "-")
    return None


def media_lines(src_ip, clock):
    dst_ip = sender["dst_ip"]
    lines = [
        "s=" + args.name,
        "i=2 channels: L, R",
        "t=0 0",
        "a=recvonly",
        f"m=audio {sender['dst_port']} RTP/AVP 97",
        f"c=IN IP4 {dst_ip}" + ("/32" if is_multicast(dst_ip) else ""),
        f"a=source-filter: incl IN IP4 {dst_ip} {src_ip}",
        "a=rtpmap:97 L24/48000/2",
        "a=fmtp:97 channel-order=SMPTE2110.(ST)",
        f"a=ptime:{args.tx_ptime_us / 1000:g}",
    ]
    refclk = refclk_line(clock)
    return lines + ([refclk] if refclk else []) + ["a=mediaclk:direct=0"]


def session_version(text):
    """The version rises each time the text changes (RFC 4566)."""
    if text != _last["body"]:
        if _last["body"] is not None:
            _last["version"] = max(_last["version"] + 1, int(time.time()))
        _last["body"] = text
    return _last["version"]


def sender_sdp(src_ip, clock):
    """The sender's SDP, with a session-level a=recvonly (ST 2110-10 Annex B). The origin and
    the source filter name src_ip. The caller holds state_lock."""
    body = media_lines(src_ip, clock)
    version = session_version("\r\n".join(body))
    origin = f"o=- {SESSION_ID} {version} IN IP4 {src_ip}"
    return "\r\n".join(["v=0", origin] + body) + "\r\n"
