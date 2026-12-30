#!/usr/bin/env python3
# Analyses an L24 stereo RTP stream with a 1 kHz tone, as the receiver side sees it. It reports
# sequence gaps, jumps and timestamp steps, the packet lengths, the levels, the 1 kHz amplitude per
# second, the largest sample step, and bursts of noise above -55 dBFS after the tone is removed.
# Usage: python3 -I tone_analysis.py GROUP PORT INTERFACE_IP SECONDS
import math
import socket
import struct
import sys
import time
from collections import Counter

FULL_SCALE = 8388608.0
WINDOW = 48000  # one second of samples
BLOCK = 120  # 2.5 ms of samples
NOISE_LIMIT_DB = -55


def db(x):
    return 20 * math.log10(max(x, 1) / FULL_SCALE)


def open_socket(group, port, interface_ip):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    try:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
    except (OSError, AttributeError):
        pass
    s.bind(("", port))
    membership = socket.inet_aton(group) + socket.inet_aton(interface_ip)
    s.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP, membership)
    s.settimeout(1)
    return s


def receive(sock, seconds):
    packets = []
    start = time.time()
    while time.time() - start < seconds:
        try:
            data, _ = sock.recvfrom(4096)
        except socket.timeout:
            continue
        packets.append((time.time(), data))
    return packets


def report_headers(packets):
    seqs = [struct.unpack(">H", d[2:4])[0] for _, d in packets]
    stamps = [struct.unpack(">I", d[4:8])[0] for _, d in packets]
    n = len(packets)
    gaps = sum(1 for i in range(1, n) if (seqs[i] - seqs[i - 1]) & 0xFFFF != 1)
    jumps = sum(1 for i in range(1, n) if (seqs[i] - seqs[i - 1]) & 0xFFFF > 1000)
    steps = Counter((stamps[i] - stamps[i - 1]) & 0xFFFFFFFF for i in range(1, n))
    lengths = Counter(len(d) for _, d in packets)
    common_steps = dict(steps.most_common(4))
    print(
        f"packets={n} seq_gaps={gaps} big_jumps={jumps} ts_steps={common_steps} "
        f"lens={dict(lengths)}"
    )


def decode_stereo(packets):
    """The left and right samples of every packet, after the 12-byte RTP header."""
    left, right = [], []
    for _, d in packets:
        payload = d[12:]
        for i in range(0, len(payload) - 5, 6):
            left.append(int.from_bytes(payload[i : i + 3], "big", signed=True))
            right.append(int.from_bytes(payload[i + 3 : i + 6], "big", signed=True))
    return left, right


def rms(samples):
    return math.sqrt(sum(x * x for x in samples) / len(samples))


def report_levels(left, right):
    peak = max(abs(x) for x in left)
    print(
        f"samples={len(left)} L rms={db(rms(left)):.1f} dBFS peak={db(peak):.1f} dBFS; "
        f"R rms={db(rms(right)):.1f}"
    )


def tone_sums(segment):
    """The cosine and sine sums of a window at 1 kHz."""
    c = sum(segment[i] * math.cos(2 * math.pi * 1000 * i / 48000) for i in range(WINDOW))
    s = sum(segment[i] * math.sin(2 * math.pi * 1000 * i / 48000) for i in range(WINDOW))
    return c, s


def report_tone(left):
    """The single-bin DFT at 1 kHz and the total energy ratio, over 1 s windows."""
    for w in range(0, min(len(left) // WINDOW, 3)):
        seg = left[w * WINDOW : (w + 1) * WINDOW]
        c, s = tone_sums(seg)
        amp = 2 * math.hypot(c, s) / WINDOW
        tot = rms(seg) * math.sqrt(2)
        print(
            f"window {w}: 1 kHz amp {db(amp):.1f} dBFS, total rms*sqrt2 {db(tot):.1f} dBFS, "
            f"tone/total {amp/tot*100:.0f}%"
        )


def report_steps(left):
    """The click detector: the largest sample-to-sample jump."""
    n = len(left)
    jump = max(abs(left[i] - left[i - 1]) for i in range(1, n))
    print(f"max sample step {db(jump):.1f} dBFS (a clean -40 dBFS 1 kHz tone has about -50 dBFS)")
    limit = 3 * 83886 * 2 * math.pi / 48 * 1.0
    big = sum(1 for i in range(1, n) if abs(left[i] - left[i - 1]) > limit)
    print("steps over 3x the tone's max step:", big)


def noisy_blocks(left):
    """The blocks of 2.5 ms whose residual, after removing the best-fit 1 kHz tone of each 1 s
    window, is above the limit, as (time in s, level in dBFS)."""
    bad = []
    for w in range(0, len(left) // WINDOW):
        seg = left[w * WINDOW : (w + 1) * WINDOW]
        c, s = (2 * x / WINDOW for x in tone_sums(seg))
        res = [
            seg[i]
            - c * math.cos(2 * math.pi * 1000 * i / 48000)
            - s * math.sin(2 * math.pi * 1000 * i / 48000)
            for i in range(WINDOW)
        ]
        for b in range(0, WINDOW - BLOCK, BLOCK):
            level = db(rms(res[b : b + BLOCK]))
            if level > NOISE_LIMIT_DB:
                bad.append((w + b / 48000, level))
    return bad


def merge_bursts(bad):
    """Blocks less than 3.1 ms apart form one burst: [start, end, peak level]."""
    runs = []
    prev = None
    for t, v in bad:
        if prev is not None and t - prev < 0.0031:
            runs[-1][1] = t
            runs[-1][2] = max(runs[-1][2], v)
        else:
            runs.append([t, t, v])
        prev = t
    return runs


def report_noise(left):
    print(
        "residual (noise) per 2.5 ms block, dBFS, after removing 1 kHz; "
        "blocks above -55 dBFS listed with time"
    )
    bad = noisy_blocks(left)
    total = (len(left) // WINDOW) * (WINDOW // BLOCK)
    print(f"blocks over -55 dBFS: {len(bad)} of {total}")
    runs = merge_bursts(bad)
    print(
        "bursts (start s, end s, peak dBFS):",
        [(round(a, 3), round(b + 0.0025, 3), round(c, 1)) for a, b, c in runs[:25]],
        "... total bursts",
        len(runs),
    )


def main():
    group, port, interface_ip, seconds = sys.argv[1], int(sys.argv[2]), sys.argv[3], sys.argv[4]
    packets = receive(open_socket(group, port, interface_ip), float(seconds))
    report_headers(packets)
    left, right = decode_stereo(packets)
    report_levels(left, right)
    report_tone(left)
    report_steps(left)
    report_noise(left)


if __name__ == "__main__":
    main()
