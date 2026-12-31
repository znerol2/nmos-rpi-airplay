#!/usr/bin/env python3
"""Checks how rtp_rx orders packets, using crafted packets over loopback. It runs on any Linux host
and needs the rtp_rx binary.

    python3 -I reorder_check.py ./rtp_rx

For each case it sends L24/48000/2 packets (125 us, 6 frames, 36 bytes of payload) in a chosen
order, with the sequence number in the first two payload bytes. rtp_rx writes the audio to a file
(--out). The test then checks the file: the packets must be in sequence order, a missing packet
must be 36 bytes of silence, and the counters (lost, reorder, late) must match. Exit status 1 if
a case fails.
"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from rtp_rx_harness import PAYLOAD_BYTES, counters, packet, run_receiver, run_to_file

BIN = sys.argv[1] if len(sys.argv) > 1 else "./rtp_rx"
TAIL = 40
COUNTER_NAMES = ("lost", "reorder", "late", "dup")


def sequence_of(chunk):
    return None if chunk == bytes(PAYLOAD_BYTES) else struct.unpack(">H", chunk[:2])[0]


def run_case(name, order, expect_out, expect):
    """order: the sequence numbers in the order they are sent.
    expect_out: the sequence numbers expected in the output, with None for silence."""
    last = max(order)
    # In-order packets after the case release every held packet or let it be given up.
    tail = list(range(last + 1, last + TAIL))
    stdout, chunks = run_to_file(BIN, order + tail, 3)
    kv = counters(stdout)
    got = [sequence_of(c) for c in chunks]
    want = expect_out + tail
    ok = got == want and all(int(kv[k]) == v for k, v in expect.items())
    print(("PASS " if ok else "FAIL ") + name, {k: kv[k] for k in COUNTER_NAMES})
    if not ok:
        print("   expected", want[:60], "\n   got     ", got[:60])
    return ok


def swapped(numbers, *pairs):
    numbers = numbers[:]
    for a, b in pairs:
        numbers[a], numbers[b] = numbers[b], numbers[a]
    return numbers


def late_by_20(numbers):
    """Packet 110 arrives right after packet 130."""
    order = [q for q in numbers if q != 110]
    order.insert(order.index(130) + 1, 110)
    return order


def silence_at(numbers, missing):
    return [None if q == missing else q for q in numbers]


def reorder_cases():
    base = list(range(100, 140))
    jump = base + list(range(5000, 5040))
    return [
        ("in order", base, base, dict(lost=0, reorder=0, late=0)),
        (
            "two adjacent swaps repaired",
            swapped(base, (10, 11), (20, 21)),
            base,
            dict(lost=0, reorder=2, late=0),
        ),
        (
            "one packet lost",
            [q for q in base if q != 120],
            silence_at(base, 120),
            dict(lost=1, reorder=0, late=0),
        ),
        (
            "one packet 20 places late (given up, dropped)",
            late_by_20(base),
            silence_at(base, 110),
            dict(lost=1, late=1),
        ),
        ("sender restart (sequence jump): no silence written", jump, jump, dict(lost=0, late=0)),
    ]


def wrap_case():
    """The packet numbers go past 65535, so they are sent as 16-bit values."""
    wrap = list(range(65520, 65536)) + list(range(0, 24))
    order = [q & 0xFFFF for q in swapped(wrap, (15, 16))]
    _, chunks = run_to_file(BIN, order + list(range(24, 60)), 3)
    got = [struct.unpack(">H", c[:2])[0] for c in chunks]
    ok = got == [q & 0xFFFF for q in wrap] + list(range(24, 60))
    print(("PASS " if ok else "FAIL ") + "sequence number wrap with a swap")
    return ok


def long_run_case():
    """40000 in-order packets, then one swapped pair. A reorder window that kept stale state made
    rtp_rx write about 25000 packets of silence here."""
    n0 = 1000
    order = list(range(n0, n0 + 40000)) + [n0 + 40001, n0 + 40000]
    order += list(range(n0 + 40002, n0 + 40060))
    kv = counters(run_receiver(BIN, order, 12, 30, every=200, pause=0.002))
    ok = int(kv["lost"]) == 0 and int(kv["reorder"]) == 1 and int(kv["late"]) == 0
    name = "one swap after 40000 in-order packets (stale reorder window)"
    print(("PASS " if ok else "FAIL ") + name, {k: kv[k] for k in ("lost", "reorder", "late")})
    return ok


def main():
    results = [run_case(*case) for case in reorder_cases()]
    results += [wrap_case(), long_run_case()]
    sys.exit(0 if all(results) else 1)


if __name__ == "__main__":
    main()
