"""ptp_restart_check.py: the PTP convergence verdict."""

import re

import pytest

import ptp_restart_check
from board import Proc
from acceptance_fixtures import failed_run, ptp_log, restart_sample


def judge(first, *rest):
    """Five restarts, the first one changed."""
    return ptp_restart_check.judge([first, *[restart_sample() for _ in range(4)]])


def test_five_clean_restarts_pass():
    v = ptp_restart_check.judge([restart_sample() for _ in range(5)])
    assert v.status == "PASS", v.invalid + v.failed


def failed_sudo():
    sample = restart_sample()
    sample["runs"]["restart"] = failed_run()
    return sample


@pytest.mark.parametrize(
    "sample",
    [
        failed_sudo(),
        restart_sample(uptime=9000.0),  # the log ends before the new start: a stale lock
        restart_sample(log=ptp_log(post=100)),  # a partial log: too few offsets
        restart_sample(log=ptp_log().split("\n", 1)[1]),  # a rotated log: no start line
        restart_sample(new=Proc("700", "400", "ptp4l")),  # the same process as before
        restart_sample(log=ptp_log(post=90, rate=16)),  # the full count in half the window
    ],
    ids=["failed sudo", "stale lock", "partial log", "rotated log", "same process", "compressed"],
)
def test_missing_or_stale_evidence_is_invalid(sample):
    assert judge(sample).status == "INVALID"


def test_a_noisy_offset_is_fail():
    noisy = re.sub(r"master offset -?\d+ s2", "master offset 900000 s2", ptp_log())
    assert judge(restart_sample(log=noisy)).status == "FAIL"


def test_an_offset_of_120_us_passes_with_the_default_limits():
    steady = re.sub(r"master offset -?\d+ s2", "master offset 120000 s2", ptp_log())
    assert judge(restart_sample(log=steady)).status == "PASS"


def test_the_log_is_read_from_the_restart_on():
    assert ptp_restart_check.journal_command(1797339600).endswith("--since @1797339600")
