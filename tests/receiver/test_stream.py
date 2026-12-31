"""rtp_rx plays only the chosen RTP stream, and keeps playing through the header forms and
restarts that real senders produce. The audio comes out of --out, a named pipe, in the
order the receiver plays it."""

import os
import signal
import socket
import subprocess
import sys
import threading
import time

import pytest

import rtpgen
from helpers import REPO, free_port
from test_smoke import rtp_rx, summary  # noqa: F401 (rtp_rx is a fixture)

GROUP = "239.1.2.3"
FIRST_SOURCE = "127.0.0.2"
SECOND_SOURCE = "127.0.0.3"


def stream_audio(ptime_us, count):
    """The audio rtpgen sends in count packets."""
    return rtpgen.payload(0, count * rtpgen.frames_per_packet(ptime_us))


class Receiver:
    """rtp_rx with its audio going to a named pipe that a thread reads to the end."""

    def __init__(self, binary, tmp_path, args):
        self.port = free_port(socket.SOCK_DGRAM)
        pipe = str(tmp_path / "audio")
        os.mkfifo(pipe)
        self.audio = b""
        self.ready = threading.Event()
        self.reader = threading.Thread(target=self.read, args=(pipe,), daemon=True)
        self.reader.start()
        cmd = [binary, "--iface", "127.0.0.1", "--port", str(self.port), "--out", pipe]
        self.proc = subprocess.Popen(
            cmd + args + ["--seconds", "20"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        # rtp_rx opens the pipe after it has bound the port and joined the group.
        if not self.ready.wait(5):
            self.proc.kill()
            pytest.fail("rtp_rx did not open its output: %s" % self.proc.communicate()[1])

    def read(self, pipe):
        with open(pipe, "rb") as f:
            self.ready.set()
            chunks = []
            while chunk := f.read(65536):
                chunks.append(chunk)
        self.audio = b"".join(chunks)

    def stop(self):
        """Lets the last packets drain, stops rtp_rx and returns its SUMMARY fields."""
        time.sleep(0.2)
        self.proc.send_signal(signal.SIGTERM)
        out, err = self.proc.communicate(timeout=10)
        assert self.proc.returncode == 0, err
        self.stderr = err
        self.reader.join(5)
        fields = summary(out)
        assert int(fields["out_drop_B"]) == 0
        return fields


@pytest.mark.parametrize("ptime_us", [125, 1000])
@pytest.mark.parametrize(
    "form", [{"ext": True}, {"csrc": (0x11111111, 0x22222222)}, {"padding": 4}], ids=str
)
def test_extended_headers_play(rtp_rx, tmp_path, ptime_us, form):
    rx = Receiver(rtp_rx, tmp_path, ["--group", GROUP, "--ptime-us", str(ptime_us)])
    count = 400
    rtpgen.send((GROUP, rx.port), count, ptime_us=ptime_us, **form)
    s = rx.stop()
    assert int(s["bad"]) == 0
    assert int(s["lost"]) == 0
    assert rx.audio == stream_audio(ptime_us, count)


@pytest.mark.parametrize("ptime_us", [125, 1000])
def test_restarted_sender_with_lower_sequence_plays(rtp_rx, tmp_path, ptime_us):
    rx = Receiver(rtp_rx, tmp_path, ["--group", GROUP, "--ptime-us", str(ptime_us)])
    count = 400
    rtpgen.send((GROUP, rx.port), count, ptime_us=ptime_us, seq_start=20000, ssrc=1)
    rtpgen.send((GROUP, rx.port), count, ptime_us=ptime_us, seq_start=10000, ssrc=2)
    s = rx.stop()
    assert int(s["late"]) == 0
    assert int(s["ssrc_change"]) == 1
    assert rx.audio == stream_audio(ptime_us, count) * 2


def send_from_two_sources(dest, count):
    """The second source sends first, so without a source check its stream would play too."""
    rtpgen.send(dest, count, src=SECOND_SOURCE, seq_start=30000, ssrc=2)
    rtpgen.send(dest, count, src=FIRST_SOURCE, seq_start=1000, ssrc=1)


def test_source_ignores_another_sender_on_the_group(rtp_rx, tmp_path):
    rx = Receiver(rtp_rx, tmp_path, ["--group", GROUP, "--source", FIRST_SOURCE])
    count = 300
    send_from_two_sources((GROUP, rx.port), count)
    s = rx.stop()
    # The source-specific join stops the other sender in the kernel, before rtp_rx counts it.
    assert int(s["pkts"]) == count
    assert int(s["src_drop"]) == 0
    assert rx.audio == stream_audio(1000, count)


def test_source_drops_and_counts_another_unicast_sender(rtp_rx, tmp_path):
    rx = Receiver(rtp_rx, tmp_path, ["--source", FIRST_SOURCE])
    count = 300
    send_from_two_sources(("127.0.0.1", rx.port), count)
    s = rx.stop()
    assert int(s["src_drop"]) == count
    assert rx.audio == stream_audio(1000, count)


def test_payload_type_drops_and_counts_other_types(rtp_rx, tmp_path):
    rx = Receiver(rtp_rx, tmp_path, ["--group", GROUP, "--pt", "97"])
    count = 300
    rtpgen.send((GROUP, rx.port), count, pt=96, seq_start=0)
    rtpgen.send((GROUP, rx.port), count, pt=97, seq_start=count)
    s = rx.stop()
    assert int(s["pt_drop"]) == count
    assert rx.audio == stream_audio(1000, count)


@pytest.mark.parametrize(
    "form, corrupt",
    [
        # The extension length is the 16-bit word after the profile, at byte 14.
        (dict(ext=True), lambda good: good[:14] + (200).to_bytes(2, "big") + good[16:]),
        # The last byte counts the padding bytes, itself included, so 0 is wrong.
        (dict(padding=4), lambda good: good[:-1] + b"\0"),
    ],
    ids=["extension longer than the packet", "padding count of zero"],
)
def test_wrong_header_lengths_are_dropped(rtp_rx, tmp_path, form, corrupt):
    rx = Receiver(rtp_rx, tmp_path, ["--group", GROUP])
    count = 50
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton("127.0.0.1"))
    for seq in range(count):
        good = rtpgen.packet(seq, seq * 48, 0x1234, 97, rtpgen.payload(seq * 48, 48), **form)
        sock.sendto(corrupt(good), (GROUP, rx.port))
        time.sleep(0.001)
    sock.close()
    s = rx.stop()
    assert int(s["bad"]) == count
    assert rx.audio == b""


def send_datagrams(rx, datagrams):
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton("127.0.0.1"))
    for datagram in datagrams:
        sock.sendto(datagram, (GROUP, rx.port))
        time.sleep(0.001)
    sock.close()


def test_oversized_datagram_is_dropped_and_counted(rtp_rx, tmp_path):
    """Cut to 1,500 bytes, this datagram would still parse as a valid packet."""
    rx = Receiver(rtp_rx, tmp_path, ["--group", GROUP])
    count = 20
    body = rtpgen.payload(0, 300)
    send_datagrams(rx, [rtpgen.packet(seq, 0, 0x1234, 97, body) for seq in range(count)])
    s = rx.stop()
    assert int(s["bad"]) == count
    assert rx.audio == b""


def test_empty_datagram_diagnostic_has_no_stale_byte(rtp_rx, tmp_path):
    rx = Receiver(rtp_rx, tmp_path, ["--group", GROUP])
    good = rtpgen.packet(0, 0, 0x1234, 97, rtpgen.payload(0, 48))
    send_datagrams(rx, [good])
    time.sleep(0.1)
    send_datagrams(rx, [b""])
    s = rx.stop()
    assert int(s["bad"]) == 1
    assert "bad packet: empty" in rx.stderr
    assert "first byte" not in rx.stderr


@pytest.mark.parametrize(
    "option",
    [["--source", "0.0.0.0"], ["--pt", "97x"], ["--pt", ""]],
    ids=["any source", "type with trailing text", "empty type"],
)
def test_a_wrong_stream_filter_stops_the_receiver(rtp_rx, option):
    cmd = [rtp_rx, "--iface", "127.0.0.1", "--group", GROUP, "--port", "5004", *option]
    done = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
    assert done.returncode == 2, done.stderr


def test_reorder_cases_still_hold(rtp_rx):
    """The reorder cases the receiver was tuned with: swaps, a lost packet, a packet given up on,
    a sequence jump, sequence wrap, and one swap after 40000 in-order packets."""
    script = os.path.join(REPO, "tests", "receiver", "reorder_check.py")
    result = subprocess.run(
        [sys.executable, "-I", script, rtp_rx], capture_output=True, text=True, timeout=120
    )
    assert result.returncode == 0, result.stdout + result.stderr
