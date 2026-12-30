"""buffer_floor.py: the receiver floor verdict, and the split into start-up and steady state."""

import io
import itertools
import sys

import pytest

import acceptance
import board
import buffer_floor
from board import Proc
from acceptance_fixtures import RX_ARGS, failed_run, floor_sample, ok_run, rx_log


def status(sample):
    return buffer_floor.judge(sample).status


def test_a_clean_run_passes_and_keeps_its_raw_timestamps():
    v = buffer_floor.judge(floor_sample())
    assert v.status == "PASS", v.invalid + v.failed


def failed_ssh():
    sample = floor_sample()
    sample["runs"]["slice"] = failed_run()
    return sample


@pytest.mark.parametrize(
    "sample",
    [
        failed_ssh(),
        floor_sample(before=Proc("250", "9000", RX_ARGS)),  # the old receiver process
        floor_sample(rows=[]),
        floor_sample(rx_log(150)),  # half the window
        floor_sample(log_start=60000, log_end=2000),  # rotated
        floor_sample(rx_log(300, pps=0)),  # no RTP
        floor_sample(xr_end=None),  # no sink counter
        floor_sample(target_us=9000),  # the override is not in the command line
        floor_sample(rx_log(300, dropped=1.0)),  # every packet came from another sender
        floor_sample(rx_log(300).replace(" src_drop=0", "")),  # rows without the drop counters
        floor_sample(rx_log(15), secs=15),  # over before the start-up ends
        floor_sample(rx_log(100) + rx_log(200, first_t=111)),  # 300 rows with a 10 s gap
        floor_sample(rx_log(300, silent=range(100, 110))),  # enough packets in total only
    ],
    ids=[
        "failed ssh",
        "same process",
        "empty samples",
        "partial log",
        "rotated log",
        "zero RTP",
        "missing sink counter",
        "override not applied",
        "all packets from another sender",
        "incomplete rows",
        "no steady window",
        "a gap in the rows",
        "ten silent seconds",
    ],
)
def test_missing_or_stale_evidence_is_invalid(sample):
    assert status(sample) == "INVALID"


@pytest.mark.parametrize(
    "sample",
    [floor_sample(rx_log(300, slip={100: 1})), floor_sample(xr_end=1)],
    ids=["steady-state slip", "sink xrun"],
)
def test_a_missed_limit_with_complete_evidence_is_fail(sample):
    assert status(sample) == "FAIL"


def test_a_restart_command_that_does_not_report_ok_is_invalid():
    sample = floor_sample()
    sample["runs"]["restart"] = ok_run("ERROR the controller refused the change\n")
    assert status(sample) == "INVALID"


def test_the_receiver_is_restarted_by_the_restart_command_with_the_password_on_stdin(
    tmp_path, monkeypatch
):
    seen = tmp_path / "stdin"
    restart = tmp_path / "restart"
    restart.write_text(f"#!/bin/sh\ncat > {seen}\necho OK restarted\n")
    restart.chmod(0o755)
    proc_reads = itertools.count()

    def fake_ssh(cmd, timeout=60):
        if cmd != board.proc_command("rtp_rx"):
            return ok_run("1000")  # the age, the log size and the xrun count
        return ok_run("100 5000 rtp_rx" if next(proc_reads) == 0 else "250 9000 rtp_rx")

    for name, value in dict(
        RECEIVER_RESTART=f"{restart} now", EXPECT_GROUP="239.2.21.1", EXPECT_PORT="5004"
    ).items():
        monkeypatch.setenv(name, value)
    monkeypatch.setenv("AES67_OUT", str(tmp_path))
    monkeypatch.setattr(buffer_floor, "ssh", fake_ssh)
    monkeypatch.setattr(sys, "argv", ["buffer_floor.py", "test", "keep", "60"])
    monkeypatch.setattr(sys, "stdin", io.StringIO("controller-secret\n"))
    with pytest.raises(SystemExit):
        buffer_floor.main()
    assert seen.read_text() == "controller-secret\n"


def test_the_summary_splits_start_up_from_steady_state():
    text = rx_log(300, slip={3: 1, 100: 4}, resync={2: 1, 200: 3})
    sample = floor_sample(text)
    out = buffer_floor.summarize(sample)
    assert (out["slip_first15"], out["slip_after15"]) == (1, 3)
    assert (out["resync_first15"], out["resync_after15"]) == (1, 2)
    assert status(floor_sample(rx_log(300, slip={3: 1}, resync={2: 1}))) == "PASS"


def test_a_row_cut_off_by_the_read_is_left_out():
    text = rx_log(300) + "t=301 pkts=2400000 lost=0 reorder=0\n   pw fill_ms=15.0 under=0\n"
    assert status(floor_sample(text)) == "PASS"
