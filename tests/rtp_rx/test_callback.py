"""The receiver's PipeWire callback, built with the PipeWire headers and run with fake stream
buffers by callback_harness.c."""

import os
import re
import subprocess

import pytest

from helpers import REPO

HERE = os.path.dirname(os.path.abspath(__file__))
WRAPPED = ["pw_stream_dequeue_buffer", "pw_stream_queue_buffer", "pw_stream_set_rate"]


@pytest.fixture(scope="module")
def checks(tmp_path_factory):
    """The harness output as {check name: {key: value}}."""
    binary = str(tmp_path_factory.mktemp("callback") / "harness")
    pipewire = subprocess.run(
        ["pkg-config", "--cflags", "--libs", "libpipewire-0.3"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.split()
    wrap = "-Wl," + ",".join("--wrap=" + name for name in WRAPPED)
    source = os.path.join(HERE, "callback_harness.c")
    folder = os.path.join(REPO, "nmos", "rtp_rx")
    cmd = ["cc", "-O2", "-Wall", "-DHAVE_PIPEWIRE", "-I" + folder, "-o", binary, source]
    cmd += [os.path.join(folder, name) for name in ("ring.c", "options.c")]
    subprocess.run(cmd + pipewire + ["-lm", wrap], check=True)
    out = subprocess.run([binary], check=True, capture_output=True, text=True).stdout
    result = {}
    for line in out.splitlines():
        name, fields = line.split(" ", 1)
        result[name] = {k: float(v) for k, v in re.findall(r"(\S+)=(\S+)", fields)}
    return result


@pytest.mark.parametrize("block", [120, 240, 480])
def test_resync_reads_only_written_frames(checks, block):
    check = checks["resync_%d" % block]
    assert check["resyncs"] == 1
    assert check["past_write"] <= 0


def test_missed_cycle_resyncs_to_target_but_jitter_does_not(checks):
    check = checks["missed_cycle"]
    assert check["resyncs"] == 1
    assert check["left"] == 576 - 480
    assert check["jitter_resyncs"] == 0


def test_second_slip_in_a_row_fades_in(checks):
    check = checks["second_slip"]
    assert check["slips"] == 2
    assert check["first"] < 0.05
    assert check["frame48"] == 1.0
