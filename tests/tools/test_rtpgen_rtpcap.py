"""Each rtpgen option goes through a real UDP socket and comes back out of rtpcap."""

import json
import os
import socket
import subprocess
import sys
import threading
import time

import rtpcap
import rtpgen
from helpers import HERE, free_port


def roundtrip(count, **kw):
    # Capture runs in a thread so the arrival times reflect the sender's pacing.
    port = free_port(socket.SOCK_DGRAM)
    s = rtpcap.open_socket(port)
    kw.setdefault("rate", 0)
    recs = []
    t = threading.Thread(target=lambda: recs.extend(rtpcap.capture(s, count=count, seconds=3)))
    t.start()
    rtpgen.send(("127.0.0.1", port), count, **kw)
    t.join()
    s.close()
    return recs


def test_ptime_sizes():
    assert {r["len"] for r in roundtrip(5, ptime_us=125)} == {12 + 36}
    assert {r["len"] for r in roundtrip(5, ptime_us=1000)} == {12 + 288}


def test_timestamp_step():
    assert [x["ts"] for x in roundtrip(5, ptime_us=125, ts_start=100)] == [100, 106, 112, 118, 124]
    assert [x["ts"] for x in roundtrip(5, ptime_us=1000, ts_start=100)] == [100, 148, 196, 244, 292]


def test_sequence_and_timestamp_wrap():
    r = roundtrip(6, seq_start=65533, ts_start=2**32 - 100)
    assert [x["seq"] for x in r] == [65533, 65534, 65535, 0, 1, 2]
    assert r[0]["ts"] == 2**32 - 100
    assert r[-1]["ts"] == (2**32 - 100 + 5 * 48) % 2**32


def test_ssrc_change():
    r = roundtrip(6, ssrc=1, ssrc_change_at=3, new_ssrc=2)
    assert [x["ssrc"] for x in r] == [1, 1, 1, 2, 2, 2]
    assert [x["seq"] for x in r] == [0, 1, 2, 3, 4, 5]


def test_extension_csrc_and_padding_change_the_packet_size():
    base = roundtrip(1)[0]["len"]
    assert roundtrip(1, ext=True)[0]["len"] == base + 8
    assert roundtrip(1, csrc=(7, 8, 9))[0]["len"] == base + 12
    assert roundtrip(1, padding=4)[0]["len"] == base + 4


def test_header_flags():
    p = rtpgen.packet(1, 2, 3, 97, b"", ext=True, csrc=(1, 2), padding=3)
    assert p[0] == 0x80 | 0x20 | 0x10 | 2
    assert p[-1] == 3
    # Two CSRC entries put the extension at byte 20: profile, length in words, then one element (ID
    # 1, length field 2).
    assert p[20:28] == bytes.fromhex("BEDE000112AABBCC")


def test_reorder():
    assert [x["seq"] for x in roundtrip(5, swap_at=1)] == [0, 2, 1, 3, 4]


def test_payload_type():
    assert {x["pt"] for x in roundtrip(3, pt=96)} == {96}


def test_rate_and_burst():
    # Time the send call itself: arrival times in the capture thread can be skewed by a scheduler
    # stall.
    port = free_port(socket.SOCK_DGRAM)
    s = rtpcap.open_socket(port)

    def send_seconds(**kw):
        t0 = time.monotonic()
        rtpgen.send(("127.0.0.1", port), 100, **kw)
        return time.monotonic() - t0

    paced = send_seconds(rate=500)
    burst = send_seconds(rate=0)
    s.close()
    # The last of 100 packets at 500 packets/s is due 198 ms after the first, so a paced run cannot
    # take less.
    assert paced >= 0.19
    assert burst < 0.1
    assert burst < paced / 2


def test_two_sources_one_port():
    port = free_port(socket.SOCK_DGRAM)
    s = rtpcap.open_socket(port)
    rtpgen.send(("127.0.0.1", port), 3, src="127.0.0.2", ssrc=1, rate=0)
    rtpgen.send(("127.0.0.1", port), 3, src="127.0.0.3", ssrc=2, rate=0)
    r = rtpcap.capture(s, count=6, seconds=3)
    s.close()
    assert sorted({(x["src"], x["ssrc"]) for x in r}) == [("127.0.0.2", 1), ("127.0.0.3", 2)]
    assert len({x["sport"] for x in r}) == 2


def test_two_sources_one_multicast_group():
    # Loopback accepts multicast and any 127.0.0.0/8 source address in the container.
    port = free_port(socket.SOCK_DGRAM)
    s = rtpcap.open_socket(port, group="239.1.2.3", iface="127.0.0.1")
    rtpgen.send(("239.1.2.3", port), 3, src="127.0.0.2", ssrc=1, rate=0)
    rtpgen.send(("239.1.2.3", port), 3, src="127.0.0.3", ssrc=2, rate=0)
    r = rtpcap.capture(s, count=6, seconds=3)
    s.close()
    assert sorted({(x["src"], x["ssrc"]) for x in r}) == [("127.0.0.2", 1), ("127.0.0.3", 2)]


def start_capture(tools, port):
    command = [sys.executable, os.path.join(tools, "rtpcap.py"), "--port", str(port)]
    command += ["--count", "4", "--seconds", "5"]
    cap = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    assert cap.stderr.readline().strip() == "ready"
    return cap


def run_generator(tools, port):
    command = [sys.executable, os.path.join(tools, "rtpgen.py"), "--dest", f"127.0.0.1:{port}"]
    command += ["--count", "4", "--ptime-us", "125", "--seq-start", "65535", "--rate", "0"]
    subprocess.run(command + ["--src", "127.0.0.4"], check=True)


def test_command_lines():
    port = free_port(socket.SOCK_DGRAM)
    tools = os.path.join(HERE, "tools")
    cap = start_capture(tools, port)
    run_generator(tools, port)
    out, _ = cap.communicate(timeout=10)
    recs = [json.loads(line) for line in out.splitlines()]
    assert [r["seq"] for r in recs] == [65535, 0, 1, 2]
    assert recs[0]["src"] == "127.0.0.4"
