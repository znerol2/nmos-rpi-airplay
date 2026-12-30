#!/usr/bin/env python3
"""rtpgen: send RTP packets of L24 stereo audio at 48 kHz.

Packet time is 125 us (6 frames, 36 bytes) or 1 ms (48 frames, 288 bytes).
The payload is a counter, so a receiver can check order: frame n holds the
value n in the left channel and -n in the right channel.

Example, two sources to one port (run both, each with its own --src):
  rtpgen.py --dest 127.0.0.1:5004 --src 127.0.0.2 --count 1000 --ssrc 1
  rtpgen.py --dest 127.0.0.1:5004 --src 127.0.0.3 --count 1000 --ssrc 2

On Linux, any 127.0.0.0/8 address works as a source address on the loopback interface.
Use it as a module: packet() builds one packet, send() runs a whole stream.
"""
import argparse
import socket
import struct
import sys
import time


def frames_per_packet(ptime_us):
    return {125: 6, 1000: 48}[ptime_us]


def payload(first_frame, frames):
    """L24 big-endian stereo: left = n, right = -n for frame number n."""
    out = bytearray()
    for n in range(first_frame, first_frame + frames):
        out += (n & 0xFFFFFF).to_bytes(3, "big") + ((-n) & 0xFFFFFF).to_bytes(3, "big")
    return bytes(out)


def packet(seq, ts, ssrc, pt, body, ext=False, csrc=(), padding=0):
    """One RTP packet (RFC 3550). ext adds a header extension of one 32-bit word in the one-byte
    form
    (profile 0xBEDE, RFC 8285): one element with ID 1 and three data bytes.
    padding is the number of padding bytes at the end, the last byte holds the count."""
    first = 0x80 | (len(csrc) & 0x0F)
    if ext:
        first |= 0x10
    if padding:
        first |= 0x20
    hdr = struct.pack("!BBHII", first, pt & 0x7F, seq & 0xFFFF, ts & 0xFFFFFFFF, ssrc & 0xFFFFFFFF)
    hdr += b"".join(struct.pack("!I", c) for c in csrc)
    if ext:
        hdr += struct.pack("!HHI", 0xBEDE, 1, 0x12AABBCC)
    pad = (b"\0" * (padding - 1) + bytes([padding])) if padding else b""
    return hdr + body + pad


def plan(
    count, ptime_us, seq_start, ts_start, ssrc, ssrc_change_at=None, new_ssrc=None, swap_at=None
):
    """The list of (seq, ts, ssrc, first_frame) tuples to send, in send order.
    ssrc_change_at: from this packet index on, use new_ssrc (sequence and timestamp continue).
    swap_at: send packet swap_at after packet swap_at + 1 (one reordering)."""
    fpp = frames_per_packet(ptime_us)
    items = []
    for i in range(count):
        s = new_ssrc if ssrc_change_at is not None and i >= ssrc_change_at else ssrc
        items.append(((seq_start + i) & 0xFFFF, (ts_start + i * fpp) & 0xFFFFFFFF, s, i * fpp))
    if swap_at is not None and 0 <= swap_at < count - 1:
        items[swap_at], items[swap_at + 1] = items[swap_at + 1], items[swap_at]
    return items


def open_socket(dest, src, iface):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind((src, 0))
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 4)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)
    if iface or dest[0].startswith("239."):
        interface = socket.inet_aton(iface or "127.0.0.1")
        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, interface)
    return s


def wait_until(due):
    """Sleeps until the time `due`, and spins for the last 0.5 ms."""
    while True:
        rest = due - time.monotonic()
        if rest <= 0:
            return
        if rest > 0.0005:
            time.sleep(rest - 0.0003)


def send(
    dest,
    count,
    ptime_us=1000,
    src="0.0.0.0",
    seq_start=0,
    ts_start=0,
    ssrc=0x1234,
    ssrc_change_at=None,
    new_ssrc=0x5678,
    ext=False,
    csrc=(),
    padding=0,
    swap_at=None,
    pt=97,
    rate=None,
    iface=None,
):
    """Send count packets to dest = (ip, port) from address src. rate is packets per second;
    None means the real-time rate for the packet time, 0 means a burst with no pacing."""
    fpp = frames_per_packet(ptime_us)
    s = open_socket(dest, src, iface)
    if rate is None:
        rate = 1e6 / ptime_us
    t0 = time.monotonic()
    items = plan(count, ptime_us, seq_start, ts_start, ssrc, ssrc_change_at, new_ssrc, swap_at)
    for n, (seq, ts, sy, first) in enumerate(items):
        if rate:
            wait_until(t0 + n / rate)
        s.sendto(packet(seq, ts, sy, pt, payload(first, fpp), ext, csrc, padding), dest)
    s.close()


def hex_int(text):
    return int(text, 0)


def add_stream_arguments(p):
    p.add_argument("--ptime-us", type=int, choices=(125, 1000), default=1000)
    p.add_argument("--count", type=int, default=1000)
    p.add_argument(
        "--seq-start", type=int, default=0, help="for example 65530 to wrap the sequence number"
    )
    p.add_argument(
        "--ts-start", type=int, default=0, help="for example 4294967200 to wrap the timestamp"
    )
    p.add_argument("--ssrc", type=hex_int, default=0x1234)
    p.add_argument(
        "--ssrc-change-at", type=int, help="packet index where the SSRC changes mid-stream"
    )
    p.add_argument("--new-ssrc", type=hex_int, default=0x5678)


def build_parser():
    p = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    p.add_argument("--dest", required=True, help="IP:PORT")
    p.add_argument(
        "--src", default="0.0.0.0", help="source address to bind (any 127.x.x.x on Linux loopback)"
    )
    p.add_argument(
        "--iface", help="multicast interface address (default 127.0.0.1 for 239.x destinations)"
    )
    add_stream_arguments(p)
    p.add_argument("--ext", action="store_true", help="add a header extension")
    p.add_argument("--csrc", default="", help="comma-separated CSRC values")
    p.add_argument("--padding", type=int, default=0, help="padding bytes at the end of each packet")
    p.add_argument("--swap-at", type=int, help="send packet N after packet N+1 (one reordering)")
    p.add_argument("--pt", type=int, default=97, help="RTP payload type")
    p.add_argument(
        "--rate", type=float, help="packets per second; 0 sends a burst (default: real time)"
    )
    return p


def main():
    a = build_parser().parse_args()
    ip, port = a.dest.rsplit(":", 1)
    csrc = [int(c, 0) for c in a.csrc.split(",") if c]
    send(
        (ip, int(port)),
        a.count,
        a.ptime_us,
        a.src,
        a.seq_start,
        a.ts_start,
        a.ssrc,
        a.ssrc_change_at,
        a.new_ssrc,
        a.ext,
        csrc,
        a.padding,
        a.swap_at,
        a.pt,
        a.rate,
        a.iface,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
