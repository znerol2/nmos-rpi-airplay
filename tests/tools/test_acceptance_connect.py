"""connect_cycles.py and connect_under_load.py: the connect verdicts, alone and under load."""

import json

import pytest

import acceptance_limits
import board
import connect_cycles
import ptp_restart_check
import connect_under_load
import stress_load
from acceptance import Verdict
from acceptance_fixtures import RX_ARGS, cycle, failed_run, load, ok_run, reading
from board import Proc, Run


def judge_cycle(**changes):
    return connect_cycles.judge([cycle(**changes)], 1)


def with_failed_ssh():
    sample = cycle()
    sample["runs"]["session_b"] = failed_run()
    return sample


def test_clean_cycles_pass():
    v = connect_cycles.judge([cycle(1), cycle(2)], 2)
    assert v.status == "PASS", v.invalid + v.failed


@pytest.mark.parametrize(
    "changes",
    [
        dict(B=reading(150.0, 1_400_000, run=failed_run())),
        dict(session_b=""),
        dict(session_c="192.0.2.50:7000"),
        dict(B=reading(150.0, 1_400_000, xr=None)),
        dict(B=reading(150.0, 1_000_001), C=reading(170.0, 1_000_002)),
        dict(B=reading(150.0, 1_400_000, proc=Proc("251", "9500", RX_ARGS))),
        dict(B=reading(150.0, 1_400_000, off=900)),
        dict(B=reading(150.0, 1_400_000, rx_t=141.0)),
        dict(connect=Run(-1, "", "timed out twice")),
        dict(session_a="192.0.2.50:7000"),
        dict(B=reading(150.0, 1_400_000, off=None)),
    ],
    ids=[
        "failed ssh",
        "missing session",
        "session after disconnect",
        "missing sink counter",
        "one packet per segment",
        "another receiver in the middle reading",
        "log shrank",
        "log stopped",
        "connect timed out",
        "session before the connect",
        "log size not read",
    ],
)
def test_missing_or_stale_evidence_is_invalid(changes):
    assert judge_cycle(**changes).status == "INVALID"


def test_a_counter_increase_is_fail():
    bumped = dict(under=1)
    sample = cycle(B=reading(150.0, 1_400_000, **bumped), C=reading(170.0, 1_560_000, **bumped))
    assert connect_cycles.judge([sample], 1).status == "FAIL"


def round_(**changes):
    data = dict(row=dict(cycle=1), cycles=ok_run("RESULT PASS: ok\n"), load=load())
    data.update(changes)
    return data


@pytest.mark.parametrize(
    "rounds, status",
    [
        ([round_()], "PASS"),
        ([round_(cycles=Run(1, "RESULT FAIL: cycle 1 connect: under up by 2\n", ""))], "FAIL"),
        ([round_(cycles=Run(1, "", "Traceback (most recent call last):"))], "INVALID"),
        ([round_(cycles=Run(0, "RESULT INVALID: no session\n", ""))], "INVALID"),
        ([round_(cycles=Run(0, "", "RESULT PASS: on standard error\n"))], "INVALID"),
        ([round_(load=load(codes=[255, None, None, 0]))], "INVALID"),
    ],
    ids=[
        "clean",
        "cycles fail",
        "cycles crashed",
        "exit code and verdict disagree",
        "verdict on standard error",
        "load died",
    ],
)
def test_a_load_round_takes_its_verdict_from_the_cycle_and_the_load(rounds, status):
    assert connect_under_load.judge(rounds, 1).status == status


def test_a_load_round_prints_its_row_as_json(monkeypatch):
    printed = '{"cycle": 1}\nRESULT PASS: 40 checks passed\n'
    monkeypatch.setattr(stress_load, "start_load", lambda mode, limit: dict(procs=[object()]))
    monkeypatch.setattr(stress_load, "read_load", lambda started: load())
    monkeypatch.setattr(stress_load, "stop_load", lambda started: 0)
    monkeypatch.setattr(board, "run_command", lambda argv, timeout: Run(0, printed, ""))
    row = connect_under_load.run_round(2)["row"]
    assert json.loads(json.dumps(row))["round"] == 2


def test_zero_trials_are_invalid():
    no_restarts = Verdict(dict(acceptance_limits.LIMITS, ptp_restarts=0))
    for v in (
        connect_cycles.judge([], 0),
        connect_under_load.judge([], 0),
        ptp_restart_check.judge([], no_restarts),
    ):
        assert v.status == "INVALID"
