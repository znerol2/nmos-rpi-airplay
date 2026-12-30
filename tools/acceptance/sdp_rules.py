"""The rules that sdp_check.py applies to an audio sender SDP, one function per group."""

import re

GROUPS = {"M": 1, "DM": 2, "ST": 2, "LtRt": 2, "51": 6, "71": 8, "222": 24, "SGRP": 4}
PTIMES = {"1", "0.5", "0.25", "0.125", "0.333", "4", "1.0", "0.50", "0.250", "0.1250"}


class Results:
    """The checks of one SDP, in the order they ran."""

    def __init__(self):
        self.items = []

    def ok(self, cond, name, detail=""):
        self.items.append((bool(cond), name, detail))


def is_multicast_without_ttl(c):
    multicast = c.group(1).startswith(("224.", "225.", "226.", "227.", "228.", "229.", "23"))
    return multicast and not c.group(2)


def check_session(lines, res):
    """The session-level lines up to the media line. Returns the o= match."""
    res.ok(lines and lines[0] == "v=0", "v=0 first line")
    o = next((l for l in lines if l.startswith("o=")), "")
    m = re.match(r"o=(\S+) (\d+) (\d+) IN IP4 (\S+)$", o)
    res.ok(m, "o= has username, session id, session version, IN IP4 address", o)
    res.ok(any(l.startswith("s=") for l in lines), "s= session name")
    res.ok("t=0 0" in lines, "t=0 0 (permanent session)")
    return m


def check_media_line(lines, media_indexes, res):
    first = lines[media_indexes[0]] if media_indexes else ""
    one_audio = len(media_indexes) == 1 and first.startswith("m=audio ")
    res.ok(
        one_audio and first.endswith(" RTP/AVP " + first.split()[-1]),
        "one m=audio line with RTP/AVP",
        first,
    )


def check_addresses(media, o_match, res):
    c = next((l for l in media if l.startswith("c=")), "")
    mc = re.match(r"c=IN IP4 (\d+\.\d+\.\d+\.\d+)(?:/(\d+))?$", c)
    res.ok(
        mc and not is_multicast_without_ttl(mc),
        "c= line, with a TTL for a multicast address",
        c,
    )
    sf = next((l for l in media if l.startswith("a=source-filter:")), "")
    msf = re.match(r"a=source-filter: incl IN IP4 (\S+) (\S+)$", sf)
    res.ok(
        msf and mc and msf.group(1) == mc.group(1),
        "a=source-filter: incl IN IP4 <destination> <source> matches c=",
        sf,
    )
    if o_match and msf:
        res.ok(
            msf.group(2) == o_match.group(4),
            "source-filter source address equals the o= address",
            f"{msf.group(2)} vs {o_match.group(4)}",
        )


def check_format(media_text, pt, res):
    """The rtpmap and ptime lines. Returns the channel count."""
    rm = re.search(rf"^a=rtpmap:{pt} (L24|L16)/(\d+)/(\d+)$", media_text, re.M)
    res.ok(rm, "a=rtpmap for the payload type: L24 or L16 / rate / channels", "")
    rate, channels = (int(rm.group(2)), int(rm.group(3))) if rm else (0, 0)
    res.ok(
        rate in (48000, 44100, 96000),
        "sampling rate 48000, 44100 or 96000 (ST 2110-30 6.1)",
        str(rate),
    )
    pm = re.search(r"^a=ptime:(\S+)$", media_text, re.M)
    res.ok(
        pm and pm.group(1) in PTIMES,
        "a=ptime present, a packet time AES67 lists (ms)",
        pm.group(1) if pm else "missing",
    )
    return channels


def count_channels(order):
    """Returns the channels the symbols add up to, and whether every symbol is known."""
    total, known = 0, True
    for sym in order.split(","):
        if sym in GROUPS:
            total += GROUPS[sym]
        elif re.fullmatch(r"U\d\d", sym):
            total += int(sym[1:])
        else:
            known = False
    return total, known


def check_channel_order(media_text, pt, channels, res):
    fm = re.search(rf"^a=fmtp:{pt} (.*)$", media_text, re.M)
    if not fm:
        res.items.append(
            (True, "channel-order not signalled (optional): channels count as Undefined", "")
        )
        return
    co = re.search(r"channel-order=SMPTE2110\.\(([^)]*)\)", fm.group(1))
    res.ok(co, "channel-order uses RFC 3190 form with convention SMPTE2110", fm.group(1))
    if not co:
        return
    total, known = count_channels(co.group(1))
    res.ok(known, "channel-order symbols are from ST 2110-30 Table 1", co.group(1))
    res.ok(
        total == channels,
        "channel-order channel count equals the rtpmap channel count",
        f"{total} vs {channels}",
    )


def check_clocks(sess, media, res):
    refclks = re.findall(r"^a=ts-refclk:(\S+)$", "\n".join(media), re.M)
    good = any(
        re.fullmatch(r"ptp=IEEE1588-2008:[0-9A-F]{2}(-[0-9A-F]{2}){7}:\d+", t)
        or t == "ptp=IEEE1588-2008:traceable"
        or re.fullmatch(r"localmac=[0-9A-F]{2}(-[0-9A-F]{2}){5}", t)
        for t in refclks
    )
    res.ok(
        good,
        "media-level a=ts-refclk in an ST 2110-10 form "
        "(ptp with EUI-64 and domain, traceable, or localmac with EUI-48)",
        ", ".join(refclks) or "missing",
    )
    res.ok(any(l == "a=mediaclk:direct=0" for l in media), "media-level a=mediaclk:direct=0")
    res.ok(
        not any(l.startswith(("a=ts-refclk", "a=mediaclk")) for l in sess),
        "ts-refclk and mediaclk are at media level, not session level",
    )


def check(sdp):
    res = Results()
    lines = [l for l in sdp.replace("\r\n", "\n").split("\n") if l]
    o_match = check_session(lines, res)
    media_indexes = [i for i, l in enumerate(lines) if l.startswith("m=")]
    check_media_line(lines, media_indexes, res)
    if not media_indexes:
        return res.items
    sess, media = lines[: media_indexes[0]], lines[media_indexes[0] :]
    media_text = "\n".join(media)
    pt = media[0].split()[-1]
    res.ok("a=recvonly" in sess, "session-level a=recvonly (ST 2110-10 Annex B)")
    check_addresses(media, o_match, res)
    channels = check_format(media_text, pt, res)
    check_channel_order(media_text, pt, channels, res)
    check_clocks(sess, media, res)
    return res.items
