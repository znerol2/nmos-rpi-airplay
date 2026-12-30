"""What nmos/clock_policy.py tells the sender to do, in strict and fallback mode. Each test steps
the clock rules with polls and times chosen by the test, as the adapter's worker would, and
applies each command to a sender that keeps its state in a dict."""

import os
import sys

import pytest

from helpers import REPO
from test_ptp_clock import LOCK_NS, OTHER, good, poll

sys.path.insert(0, os.path.join(REPO, "nmos"))
import clock_policy  # noqa: E402 (needs the path above)
import ptp_clock  # noqa: E402 (needs the path above)


def lost(start, end):
    """The port in LISTENING, one poll a second from start up to end, as when Sync stops."""
    return [(t, poll(port_state="LISTENING")) for t in range(start, end)]


def pulled_in(start):
    """The port back in SLAVE at 1.2 ms, falling 0.2 ms a poll, then settled."""
    offsets = [1_200_000 - 200_000 * i for i in range(6)] + [100] * 10
    return [(start + i, poll(offset=offset)) for i, offset in enumerate(offsets)]


def valid_clock():
    clock = ptp_clock.new_clock(127)
    for now, one_poll in good(0):
        clock = ptp_clock.next_clock(clock, one_poll, now, LOCK_NS)
    assert clock["state"] == "valid"
    return clock


def follow(mode, steps, enabled=True, answers=True):
    """Runs the steps from a valid clock and a sender that sends with (37, 1). Returns the
    commands as (time, command, (U, G)) and the clock that the SDP names at each time."""
    clock = valid_clock()
    sender = {"ok": True, "sending": True, "utc_offset": 37, "clock_generation": 1}
    commands, named = [], {}
    for now, one_poll in steps:
        clock = ptp_clock.next_clock(clock, one_poll, now, LOCK_NS)
        running = sender if answers else None
        command = clock_policy.next_command(mode, clock, one_poll, enabled, running)
        named[now] = clock_policy.sender_clock(mode, clock)
        if command == "stop":
            sender["sending"] = False
            commands.append((now, command, None))
        elif command:
            published = (clock["utc_offset"], clock["generation"])
            sender.update(sending=True, utc_offset=published[0], clock_generation=published[1])
            commands.append((now, command, published))
    return commands, named


def test_strict_keeps_sending_through_holdover_and_stops_when_it_ends():
    steps = lost(10, 30) + good(30) + lost(40, 91) + good(91)
    commands, named = follow("strict", steps)
    assert commands == [(70, "stop", None), (100, "start", (37, 1))]
    assert set(named.values()) == {"ptp"}


def test_strict_refuses_a_start_unless_the_clock_is_valid():
    clock = valid_clock()
    for now, one_poll in lost(10, 71) + good(71):
        clock = ptp_clock.next_clock(clock, one_poll, now, LOCK_NS)
        refusal = clock_policy.start_refusal("strict", clock, one_poll)
        assert (refusal is None) == (clock["state"] == "valid"), (now, clock["state"])


@pytest.mark.parametrize(
    "changed, published",
    [({"gmid": OTHER, "offset": 80_000}, (37, 2)), ({"utc_offset": 38}, (38, 2))],
    ids=["new grandmaster", "new UTC offset"],
)
def test_strict_stops_on_a_new_clock_and_starts_once_it_settles(changed, published):
    commands, _ = follow("strict", [(10, poll(**changed))] + good(11, **changed))
    assert commands == [(10, "stop", None), (20, "start", published)]


def test_fallback_keeps_sending_and_names_its_own_clock_while_invalid():
    commands, named = follow("fallback", lost(10, 81) + good(81))
    assert commands == []
    assert [t for t, name in named.items() if name == "internal"] == list(range(40, 90))


def test_fallback_relabels_the_generation_for_a_new_grandmaster():
    changed = {"gmid": OTHER, "offset": 80_000}
    commands, named = follow("fallback", [(10, poll(**changed))] + good(11, **changed))
    assert commands == [(20, "start", (37, 2))]
    assert [t for t, name in named.items() if name == "internal"] == list(range(10, 20))


def test_fallback_restarts_on_a_new_utc_offset_once_it_is_valid():
    commands, _ = follow("fallback", [(10, poll(utc_offset=38))] + good(11, utc_offset=38))
    assert commands == [(20, "restart", (38, 2))]


def test_fallback_stops_while_the_clock_is_pulled_in_over_1_ms():
    commands, _ = follow("fallback", lost(10, 81) + pulled_in(81))
    assert commands == [(81, "stop", None), (82, "start", (37, 1))]


def test_fallback_neither_stops_nor_refuses_while_a_valid_clock_is_pulled_in():
    commands, _ = follow("fallback", lost(10, 20) + pulled_in(20))
    assert commands == []
    holdover = ptp_clock.next_clock(valid_clock(), None, 10, LOCK_NS)
    back = poll(offset=1_200_000)
    clock = ptp_clock.next_clock(holdover, back, 20, LOCK_NS)
    assert clock["state"] == "valid"
    assert clock_policy.start_refusal("fallback", clock, back) is None


def test_fallback_allows_a_start_once_a_clock_was_valid_unless_it_is_pulled_in():
    clock = ptp_clock.new_clock(127)
    assert clock_policy.start_refusal("fallback", clock, poll()) is not None
    clock = valid_clock()
    holdover = ptp_clock.next_clock(clock, None, 10, LOCK_NS)
    assert holdover["state"] == "holdover"
    assert clock_policy.start_refusal("fallback", holdover, None) is None
    invalid = ptp_clock.next_clock(holdover, None, 70, LOCK_NS)
    assert invalid["state"] == "invalid"
    assert clock_policy.start_refusal("fallback", invalid, None) is None
    assert clock_policy.start_refusal("fallback", invalid, poll(offset=1_200_000)) is not None


BUSY = lost(10, 81) + pulled_in(81) + [(97, poll(utc_offset=38))] + good(98, utc_offset=38)


@pytest.mark.parametrize("mode", ["strict", "fallback"])
def test_no_command_for_a_sender_that_doesnt_answer(mode):
    commands, _ = follow(mode, BUSY, answers=False)
    assert commands == []


@pytest.mark.parametrize("mode", ["strict", "fallback"])
def test_a_sender_that_is_not_enabled_is_only_stopped_while_it_sends(mode):
    commands, _ = follow(mode, BUSY, enabled=False)
    assert commands == [(10, "stop", None)]
