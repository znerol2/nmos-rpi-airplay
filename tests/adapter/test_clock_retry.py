"""The clock worker tries again, once a poll, until the sender is where the clock mode wants it.
Holdover lasts 2 s here."""

import time

from harness import FakeSender, pmc_reply, wait_for


def enabled_sender(adapter):
    sender = FakeSender(adapter.path("run", "sender.ctl"))
    assert wait_for(lambda: adapter.status()["ptp"]["locked"], seconds=15)
    assert adapter.patch("/api/v1/sender", {"active": True})[0] == 200
    return sender


def test_strict_stops_a_sender_that_answers_only_after_the_clock_turned_invalid(strict_adapter):
    sender = enabled_sender(strict_adapter)
    sender.unanswered.add("status")
    strict_adapter.script("pmc", pmc_reply(port_state="LISTENING"))
    assert wait_for(lambda: strict_adapter.status()["ptp"]["state"] == "invalid", seconds=6)
    time.sleep(2)
    assert "stop" not in sender.commands
    sender.unanswered.clear()
    assert wait_for(lambda: "stop" in sender.commands, seconds=3)


def test_strict_starts_the_sender_again_after_a_start_that_failed(strict_adapter):
    sender = enabled_sender(strict_adapter)
    strict_adapter.script("pmc", pmc_reply(port_state="LISTENING"))
    assert wait_for(lambda: "stop" in sender.commands, seconds=6)
    sender.failed_starts = 1
    strict_adapter.script("pmc", pmc_reply())
    # The PATCH, the start that failed, and the one after it.
    assert wait_for(lambda: sender.commands.count("start 37 1") == 3, seconds=20)
    assert wait_for(lambda: strict_adapter.status()["sender"]["active"], seconds=5)


def test_a_start_that_keeps_failing_is_logged_once(adapter):
    sender = enabled_sender(adapter)
    sender.failed_starts = 1000
    # The PATCH fails too, and wakes the worker, which tries once a poll from then on.
    assert adapter.patch("/api/v1/sender", {"active": True})[0] == 500
    assert wait_for(lambda: sender.commands.count("start 37 1") >= 5, seconds=15)
    lines = adapter.log_lines()
    assert len([line for line in lines if line.endswith(": sender start")]) == 1
    assert len([line for line in lines if " clock worker: sender start failed" in line]) == 1
