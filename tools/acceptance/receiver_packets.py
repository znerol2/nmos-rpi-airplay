"""Checks that the receiver took in as many packets as its packet time implies."""

import board
from receiver_rows import accepted, option


def packets_per_second(v, args, what):
    """The share of the packets that the receiver's packet time implies, per second, or None."""
    ptime = board.parse_int(option(args, "ptime-us") or "")
    if v.need(ptime and ptime > 0, f"{what}: no --ptime-us on the receiver command line"):
        return 1e6 / ptime * v.lim("rtp_min_fraction")
    return None


def enough_packets(v, rate, seconds, count, what):
    wanted = seconds * rate
    v.need(
        count >= wanted,
        f"{what}: {count:g} RTP packets accepted in {seconds:g} s, expected {wanted:g} or more",
    )


def check_packets(v, args, seconds, count, what):
    """The receiver accepted at least the share of the packets that its packet time implies."""
    rate = packets_per_second(v, args, what)
    if rate is not None:
        enough_packets(v, rate, seconds, count, what)


def check_rtp(v, sample, rows):
    """Enough packets in total, and in every second after the start-up."""
    args = sample["after"].args if sample["after"] else ""
    rate = packets_per_second(v, args, "receiver")
    if rate is None:
        return
    enough_packets(v, rate, rows[-1]["t"], accepted(rows[-1]), "receiver")
    steady = [r for r in rows if r["t"] > v.lim("startup_seconds")]
    pairs = list(zip(steady, steady[1:]))
    slow = [b for a, b in pairs if accepted(b) - accepted(a) < rate * (b["t"] - a["t"])]
    v.need(not slow, f"receiver: too few packets in {len(slow)} of {len(pairs)} steady seconds")
