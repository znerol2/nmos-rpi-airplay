"""aes67-sender fed from standard input: the RTP timestamp advances by one packet time per
packet."""

import glob
import os
import socket
import subprocess
import sys

import pytest

import rtpcap
from helpers import REPO, free_port

SECONDS = 1.0


@pytest.fixture(scope="module")
def sender(tmp_path_factory):
    out = tmp_path_factory.mktemp("sender") / "aes67-sender"
    subprocess.run(
        [
            "cc",
            "-O2",
            "-Wall",
            "-o",
            str(out),
            *glob.glob(os.path.join(REPO, "sender", "*.c")),
            "-lpthread",
            "-lm",
        ],
        check=True,
    )
    return str(out)


def run_sender(sender, ptime_us):
    port = free_port(socket.SOCK_DGRAM)
    s = rtpcap.open_socket(port)
    # 1.5 s of silence in S24_3LE stereo: more than the 50 ms the sender buffers before it starts,
    # less than its 2.7 s ring.
    audio = bytes(6 * 48000 * 3 // 2)
    # --high-ms is raised so that the whole input counts as buffered; --no-sap keeps the SAP
    # announcement off the network.
    p = subprocess.Popen(
        [
            sender,
            "--dest",
            "127.0.0.1",
            "--bind",
            "127.0.0.1",
            "--port",
            str(port),
            "--no-sap",
            "--ptime-us",
            str(ptime_us),
            "--high-ms",
            "2000",
            "--seconds",
            str(SECONDS),
        ],
        stdin=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    p.stdin.write(audio)
    p.stdin.flush()
    recs = rtpcap.capture(s, seconds=SECONDS + 1.5)
    p.stdin.close()
    p.wait(timeout=10)
    s.close()
    return recs, p.stderr.read().decode()


@pytest.mark.parametrize("ptime_us, step, size", [(125, 6, 36), (1000, 48, 288)])
def test_timestamp_step(sender, ptime_us, step, size):
    recs, log = run_sender(sender, ptime_us)
    assert len(recs) > 0.9 * SECONDS * 1e6 / ptime_us, log
    assert {r["len"] for r in recs} == {12 + size}
    assert {r["pt"] for r in recs} == {97}
    for a, b in zip(recs, recs[1:]):
        assert (b["ts"] - a["ts"]) % 2**32 == step
        assert (b["seq"] - a["seq"]) % 65536 == 1
