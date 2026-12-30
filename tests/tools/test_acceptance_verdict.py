"""The shared verdict: PASS, FAIL and INVALID, the limits, and the exit codes."""

import json

import pytest

import acceptance
import board
from acceptance_fixtures import failed_run, ok_run


@pytest.mark.parametrize(
    "need, meet, status",
    [(True, True, "PASS"), (True, False, "FAIL"), (False, False, "INVALID")],
)
def test_the_status_the_exit_code_and_the_last_line(need, meet, status, capsys):
    v = acceptance.Verdict()
    v.need(need, "evidence is missing")
    v.meet(meet, "limit is missed")
    assert v.status == status
    with pytest.raises(SystemExit) as stop:
        v.finish()
    assert (stop.value.code == 0) is (status == "PASS")
    assert capsys.readouterr().out.strip().splitlines()[-1].startswith(f"RESULT {status}")


def test_a_failed_command_makes_the_run_invalid():
    v = acceptance.Verdict()
    v.ran(ok_run(), "ls")
    assert v.status == "PASS"
    v.ran(failed_run(), "sudo systemctl restart")
    assert v.status == "INVALID" and "255" in v.invalid[0]


def test_the_sample_count_must_be_within_one_percent():
    v = acceptance.Verdict()
    v.window(1426, 1440, "offsets")
    assert v.status == "PASS"
    v.window(700, 1440, "offsets")
    assert v.status == "INVALID"


def test_the_limits_are_settings_and_the_output_reports_them(monkeypatch, capsys):
    monkeypatch.setenv("AES67_LIMITS", json.dumps({"ptp_p99_us": 40}))
    v = acceptance.Verdict()
    assert v.lim("ptp_p99_us") == 40 and v.lim("ptp_restarts") == 5
    with pytest.raises(SystemExit):
        v.finish()
    assert '"ptp_p99_us": 40' in capsys.readouterr().out
    monkeypatch.setenv("AES67_LIMITS", json.dumps({"ptp_p99": 40}))
    with pytest.raises(SystemExit):
        acceptance.Verdict()


def test_the_process_check_compares_pid_and_start_time():
    first = board.parse_proc("100 5000 rtp_rx --port 5004\n")
    assert board.same_process(first, board.parse_proc("100 5000 rtp_rx\n"))
    assert not board.same_process(first, board.parse_proc("100 9000 rtp_rx\n"))
    assert board.parse_proc("") is None


def test_raw_timestamps_are_kept_in_the_output_folder(tmp_path, monkeypatch):
    monkeypatch.setenv("AES67_OUT", str(tmp_path))
    path = acceptance.save_raw("run-1", dict(started=1000.5, runs=[failed_run()]))
    assert json.load(open(path))["started"] == 1000.5
