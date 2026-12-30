"""The clock rules of nmos/ptp_clock.py, fed with polls and times chosen by the test."""

import os
import sys

import pytest

from harness import DATASETS, pmc_reply
from helpers import REPO

sys.path.insert(0, os.path.join(REPO, "nmos"))
import ptp_clock  # noqa: E402 (needs the path above)

GM = "00-11-22-FF-FE-33-44-55"
OTHER = "66-77-88-FF-FE-99-AA-BB"
LOCK_NS = 250_000


def poll(gmid=GM, port_state="SLAVE", offset=100, utc_offset=37, timescale=True):
    return {
        "port_state": port_state,
        "gmid": gmid,
        "offset_ns": offset,
        "utc_offset": utc_offset,
        "timescale": timescale,
        "traceable": False,
    }


def good(start, count=10, **fields):
    """count good polls, one a second from start."""
    return [(start + i, poll(**fields)) for i in range(count)]


def over(*times):
    return [(t, poll(offset=300_000)) for t in times]


LOST = [(10, None)]
BACK = [(20, poll())]

CASES = {
    "nine good polls are not enough": (good(0, 9), "invalid", 0),
    "ten good polls make it valid": (good(0), "valid", 1),
    "an offset of 150 us restarts the count": (
        good(0, 5) + [(5, poll(offset=150_000))] + good(6, 9),
        "invalid",
        0,
    ),
    "a new grandmaster restarts the count": (good(0, 5) + good(5, 9, gmid=OTHER), "invalid", 0),
    "a poll outside SLAVE restarts the count": (
        good(0, 5) + [(5, poll(port_state="LISTENING"))] + good(6, 9),
        "invalid",
        0,
    ),
    "a poll without the PTP timescale restarts the count": (
        good(0, 5) + [(5, poll(timescale=False))] + good(6, 9),
        "invalid",
        0,
    ),
    "a failed poll restarts the count": (good(0, 5) + [(5, None)] + good(6, 9), "invalid", 0),
    "a failed poll starts holdover": (good(0) + LOST, "holdover", 1),
    "a port that leaves SLAVE starts holdover": (
        good(0) + [(10, poll(port_state="LISTENING"))],
        "holdover",
        1,
    ),
    "the same grandmaster ends holdover": (good(0) + LOST + BACK, "valid", 1),
    "29 s of holdover keep it": (good(0) + LOST + [(39, None)], "holdover", 1),
    "30 s of holdover end it": (good(0) + LOST + [(40, None)], "invalid", 1),
    "another grandmaster in holdover ends it": (
        good(0) + LOST + [(11, poll(gmid=OTHER))],
        "invalid",
        1,
    ),
    "the lock limit waits 15 s after holdover": (
        good(0) + LOST + BACK + over(21, 22, 23),
        "valid",
        1,
    ),
    "then 3 polls over the limit end it": (
        good(0) + LOST + BACK + over(35, 36, 37),
        "invalid",
        1,
    ),
    "2 polls over the limit keep it": (good(0) + over(10, 11) + good(12, 1), "valid", 1),
    "the polls over the limit must come in a row": (
        good(0) + over(10, 11) + good(12, 1) + over(13),
        "valid",
        1,
    ),
    "3 polls over the limit end it": (good(0) + over(10, 11, 12), "invalid", 1),
    "the same clock again keeps the generation": (
        good(0) + over(10, 11, 12) + good(13),
        "valid",
        1,
    ),
    "another grandmaster ends it": (good(0) + [(10, poll(gmid=OTHER))], "invalid", 1),
    "a new grandmaster gets the next generation": (
        good(0) + [(10, poll(gmid=OTHER))] + good(11, gmid=OTHER),
        "valid",
        2,
    ),
    "a new UTC offset gets the next generation": (
        good(0) + [(10, poll(utc_offset=38))] + good(11, utc_offset=38),
        "valid",
        2,
    ),
    "the PTP timescale off ends it": (good(0) + [(10, poll(timescale=False))], "invalid", 1),
}


@pytest.mark.parametrize("steps, state, generation", CASES.values(), ids=CASES.keys())
def test_clock_rules(steps, state, generation):
    clock = ptp_clock.new_clock(127)
    for now, one_poll in steps:
        clock = ptp_clock.next_clock(clock, one_poll, now, LOCK_NS)
    assert (clock["state"], clock["generation"]) == (state, generation)
    if state == "valid":
        last = steps[-1][1]
        assert (clock["gmid"], clock["utc_offset"]) == (last["gmid"], last["utc_offset"])


def test_parse_pmc_takes_each_field_from_its_own_dataset():
    text = pmc_reply(offset=-80, utc_offset=37, announced_utc_offset=38)
    assert ptp_clock.parse_pmc(text) == {
        "port_state": "SLAVE",
        "gmid": GM,
        "offset_ns": -80,
        # The offset ptp4l applies, not the one the grandmaster announces.
        "utc_offset": 37,
        # The grandmaster's flags, not those of the local clock.
        "timescale": True,
        "traceable": True,
    }


@pytest.mark.parametrize("missing", DATASETS)
def test_a_reply_without_a_dataset_is_a_failed_poll(missing):
    assert ptp_clock.parse_pmc(pmc_reply(missing=missing)) is None
