"""rtp_rx built without PipeWire counts what it receives. Without --pw-node it only counts and
measures."""

import glob
import os
import re
import socket
import struct
import subprocess
import time

import pytest

import rtpgen
from helpers import REPO, free_port

SECONDS = 2


@pytest.fixture(scope="module")
def rtp_rx(tmp_path_factory):
    out = tmp_path_factory.mktemp("rtp_rx") / "rtp_rx"
    sources = sorted(glob.glob(os.path.join(REPO, "nmos", "rtp_rx", "*.c")))
    subprocess.run(["cc", "-O2", "-Wall", "-Wextra", "-o", str(out), *sources], check=True)
    return str(out)


def summary(output):
    line = next(l for l in output.splitlines() if l.startswith("SUMMARY"))
    return {k: v for k, v in re.findall(r"(\S+?)=(\S+)", line)}


def joined(group, device):
    """True when /proc/net/igmp lists the group on the device (Linux)."""
    want = "%08X" % struct.unpack("=I", socket.inet_aton(group))[0]
    on_device = False
    with open("/proc/net/igmp") as f:
        for line in f:
            if not line[0].isspace():
                fields = line.split()
                on_device = len(fields) > 1 and fields[1].rstrip(":") == device
            elif on_device and line.split()[0] == want:
                return True
    return False


def wait_for_join(rx, group, device, seconds=5):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if rx.poll() is not None:
            pytest.fail(
                f"rtp_rx exited with {rx.returncode} before it joined {group}: {rx.stderr.read()}"
            )
        if joined(group, device):
            return
        time.sleep(0.02)
    rx.kill()
    pytest.fail(f"rtp_rx did not join {group} on {device} within {seconds} s (see /proc/net/igmp)")


@pytest.mark.parametrize("ptime_us, pps", [(1000, 1000), (125, 8000)])
def test_counts_packets_without_loss(rtp_rx, ptime_us, pps):
    port = free_port(socket.SOCK_DGRAM)
    rx = subprocess.Popen(
        [
            rtp_rx,
            "--iface",
            "127.0.0.1",
            "--group",
            "239.1.2.3",
            "--port",
            str(port),
            "--ptime-us",
            str(ptime_us),
            "--seconds",
            str(SECONDS + 1),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    wait_for_join(rx, "239.1.2.3", "lo")
    count = pps * SECONDS
    rtpgen.send(("239.1.2.3", port), count, ptime_us=ptime_us, seq_start=65000)
    out, err = rx.communicate(timeout=15)
    assert rx.returncode == 0, err
    s = summary(out)
    assert int(s["pkts"]) == count
    assert int(s["lost"]) == 0
    assert int(s["bad"]) == 0
