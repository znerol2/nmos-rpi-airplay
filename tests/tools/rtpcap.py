#!/usr/bin/env python3
"""rtpcap: receive RTP packets and print one JSON line per packet.

Fields: t (arrival time, seconds, CLOCK_MONOTONIC), src, sport, seq, ts, ssrc, pt, len (bytes on the
wire).
Stops after --count packets or --seconds seconds, whichever comes first.
Use it as a module: capture() returns the list of records.

  rtpcap.py --port 5004 --seconds 3 > packets.jsonl
  rtpcap.py --port 5004 --group 239.1.2.3 --iface 127.0.0.1 --count 100
"""
import argparse
import json
import socket
import struct
import sys
import time


def open_socket(port, group=None, iface="127.0.0.1", bind=None):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4 << 20)
    s.bind((group or bind or "0.0.0.0", port))
    if group:
        s.setsockopt(
            socket.IPPROTO_IP,
            socket.IP_ADD_MEMBERSHIP,
            socket.inet_aton(group) + socket.inet_aton(iface),
        )
    return s


def parse(data, addr, t):
    b0, b1, seq, ts, ssrc = struct.unpack("!BBHII", data[:12])
    return {
        "t": t,
        "src": addr[0],
        "sport": addr[1],
        "seq": seq,
        "ts": ts,
        "ssrc": ssrc,
        "pt": b1 & 0x7F,
        "len": len(data),
    }


def capture(s, count=0, seconds=0.0, on_ready=None):
    """Read from socket s. Returns the records."""
    out = []
    end = time.monotonic() + seconds if seconds else None
    if on_ready:
        on_ready()
    while (not count or len(out) < count) and (end is None or time.monotonic() < end):
        s.settimeout(0.1)
        try:
            data, addr = s.recvfrom(2048)
        except socket.timeout:
            continue
        out.append(parse(data, addr, time.monotonic()))
    return out


def main():
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--port", type=int, required=True)
    p.add_argument("--group", help="multicast group to join")
    p.add_argument("--iface", default="127.0.0.1", help="interface address for the group")
    p.add_argument("--bind", help="unicast address to bind (default any)")
    p.add_argument("--count", type=int, default=0)
    p.add_argument("--seconds", type=float, default=0.0)
    a = p.parse_args()
    if not a.count and not a.seconds:
        p.error("give --count or --seconds")
    s = open_socket(a.port, a.group, a.iface, a.bind)
    for rec in capture(
        s, a.count, a.seconds, on_ready=lambda: print("ready", file=sys.stderr, flush=True)
    ):
        print(json.dumps(rec), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
