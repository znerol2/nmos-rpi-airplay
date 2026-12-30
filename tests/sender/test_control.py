"""aes67-sender through its control socket: send counters, source address and RTP epoch."""

import os
import socket
import subprocess
import time

import pytest

import rtpcap
from helpers import free_port
from control_client import ctl, running, status_when
from test_smoke import sender

# A wrong UTC offset moves the timestamps by 48,000 ticks per second. 100 ms tells it apart
# from the delivery delay of a loaded machine.
LAG_BOUND = 4800


def test_failed_send_is_not_counted_as_sent(sender, tmp_path):
    # A preloaded sendto() that always fails, as a local firewall or a missing route would.
    shim = tmp_path / "failing_sendto.c"
    shim.write_text(
        "#include <errno.h>\n#include <sys/socket.h>\n"
        "ssize_t sendto(int fd, const void *buf, size_t len, int flags,\n"
        "               const struct sockaddr *to, socklen_t tolen) {\n"
        "    errno = EPERM;\n    return -1;\n}\n"
    )
    library = str(tmp_path / "failing_sendto.so")
    subprocess.run(["cc", "-shared", "-fPIC", "-o", library, str(shim)], check=True)
    env = dict(os.environ, LD_PRELOAD=library)
    with running(sender, tmp_path, free_port(socket.SOCK_DGRAM), env=env) as control:
        status = status_when(control, lambda st: st.get("send_attempts", 0) > 100)
    assert status["packets_sent"] == 0, status
    assert status["send_attempts"] > 100, status
    assert status["send_errors"] == status["send_attempts"], status


@pytest.mark.parametrize("ptime_us", ["125", "1000"])
def test_reported_source_matches_the_wire_after_a_destination_change(sender, tmp_path, ptime_us):
    first_port = free_port(socket.SOCK_DGRAM)
    second_port = free_port(socket.SOCK_DGRAM)
    first = rtpcap.open_socket(first_port)
    second = rtpcap.open_socket(second_port)
    with running(sender, tmp_path, first_port, "--ptime-us", ptime_us) as control:
        before = rtpcap.capture(first, count=50, seconds=3)
        assert ctl(control, f"set 127.0.0.1 {second_port}")["ok"]
        after = rtpcap.capture(second, count=50, seconds=3)
        status = ctl(control, "status")
    first.close()
    second.close()
    assert before and after, status
    reported = (status.get("src_ip"), status.get("src_port"))
    assert {(r["src"], r["sport"]) for r in before + after} == {reported}
    assert status["packets_sent"] == status["send_attempts"], status
    assert status["send_errors"] == 0, status


def wall_clock_lag(records, utc_offset):
    """For each packet, the RTP ticks between its arrival on the wall clock and its timestamp."""
    wall_minus_monotonic = time.time() - time.monotonic()
    lags = []
    for r in records:
        arrival = round((r["t"] + wall_minus_monotonic + utc_offset) * 48000)
        lags.append((arrival - r["ts"] + 2**31) % 2**32 - 2**31)
    return lags


@pytest.mark.parametrize(
    "command, utc_option, utc_offset, generation",
    [("start 38 7", "37", 38, 7), ("start", "35", 35, None)],
)
def test_start_sets_the_rtp_epoch(sender, tmp_path, command, utc_option, utc_offset, generation):
    port = free_port(socket.SOCK_DGRAM)
    capture = rtpcap.open_socket(port)
    with running(sender, tmp_path, port, "--idle", "--utc", utc_option) as control:
        reply = ctl(control, command)
        records = rtpcap.capture(capture, count=50, seconds=3)
        status = ctl(control, "status")
    capture.close()
    assert reply.get("ok"), reply
    for answer in (reply, status):
        assert answer.get("utc_offset") == utc_offset, answer
        assert answer.get("clock_generation", "missing") == generation, answer
    assert records
    # The packet that arrived soonest after its send time shows the epoch.
    assert -LAG_BOUND < min(wall_clock_lag(records, utc_offset)) < LAG_BOUND


def test_malformed_start_is_refused(sender, tmp_path):
    bad = ["start 38", "start 38 x", "start 38 7 9", "start -1 7", "start 256 7"]
    with running(sender, tmp_path, free_port(socket.SOCK_DGRAM), "--idle") as control:
        replies = {command: ctl(control, command) for command in bad}
        status = ctl(control, "status")
    for command, reply in replies.items():
        assert reply["ok"] is False, command
        assert "start U G" in reply["error"], (command, reply)
    assert status["sending"] is False


def test_a_running_stream_keeps_its_utc_offset(sender, tmp_path):
    with running(sender, tmp_path, free_port(socket.SOCK_DGRAM), "--idle") as control:
        first = ctl(control, "start 37 1")
        changed = ctl(control, "start 38 2")
        repeated = ctl(control, "start 37 3")
        status = ctl(control, "status")
    assert first["ok"] and repeated["ok"]
    assert changed["ok"] is False and "stop" in changed["error"]
    assert (status["utc_offset"], status["clock_generation"]) == (37, 3)


def ssrcs_after(control, capture, command):
    """Stops the stream, runs a start command and returns its reply and the SSRCs on the wire."""
    ctl(control, "stop")
    rtpcap.capture(capture, seconds=0.3)  # the packets sent before the stop
    reply = ctl(control, command)
    return reply, {r["ssrc"] for r in rtpcap.capture(capture, count=20, seconds=3)}


def test_a_new_offset_after_a_stop_gets_a_new_ssrc(sender, tmp_path):
    port = free_port(socket.SOCK_DGRAM)
    capture = rtpcap.open_socket(port)
    with running(sender, tmp_path, port, "--idle") as control:
        steps = [
            ssrcs_after(control, capture, c) for c in ("start 37 1", "start 37 2", "start 38 3")
        ]
        status = ctl(control, "status")
    capture.close()
    assert all(reply["ok"] for reply, _ in steps), steps
    first, same_offset, new_offset = (ssrcs for _, ssrcs in steps)
    assert len(first) == 1 and same_offset == first
    assert len(new_offset) == 1 and new_offset != first
    assert {status["ssrc"]} == new_offset
