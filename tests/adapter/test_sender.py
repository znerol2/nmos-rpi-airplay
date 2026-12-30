"""The sender through a fake control socket: the published source and the clock it starts with."""

from harness import FakeSender, pmc_reply, wait_for


def test_sender_start_publishes_the_bound_port_and_the_clock(adapter):
    sender = FakeSender(adapter.path("run", "sender.ctl"))
    # The clock counts as valid after ten good polls, one a second.
    assert wait_for(lambda: adapter.status()["ptp"]["locked"], seconds=15)

    status, answer = adapter.patch("/api/v1/sender", {"active": True, "dst_port": 5006})
    assert status == 200, answer
    assert (answer["src_ip"], answer["src_port"]) == ("10.0.0.5", 40000)
    assert "set 239.0.5.1 5006" in sender.commands
    assert "start 37 1" in sender.commands
    status = adapter.status()
    assert status["sender"]["src_port"] == 40000
    assert status["sender"]["dst_port"] == 5006
    assert (status["sender"]["utc_offset"], status["sender"]["clock_generation"]) == (37, 1)
    assert "a=ts-refclk:ptp=IEEE1588-2008:00-11-22-FF-FE-33-44-55:127" in status["sender"]["sdp"]

    assert adapter.patch("/api/v1/sender", {"active": False})[0] == 200
    assert "stop" in sender.commands
    # While the grandmaster is lost, the clock is in holdover and nothing new starts.
    adapter.script("pmc", pmc_reply(port_state="LISTENING"))
    assert wait_for(lambda: adapter.status()["ptp"]["state"] == "holdover")
    status, answer = adapter.patch("/api/v1/sender", {"active": True})
    assert status == 409, answer
    # The SDP keeps naming the published clock.
    assert "ts-refclk:ptp=IEEE1588-2008:00-11-22" in adapter.status()["sender"]["sdp"]


def test_a_sender_that_sends_nothing_is_stopped_and_keeps_its_destination(adapter):
    sender = FakeSender(adapter.path("run", "sender.ctl"))
    sender.frozen = True
    assert wait_for(lambda: adapter.status()["ptp"]["locked"], seconds=15)

    status, answer = adapter.patch("/api/v1/sender", {"active": True, "dst_port": 5006})
    assert status == 500
    assert "did not start sending" in answer["error"]
    assert "stop" in sender.commands
    assert sender.destination == ("239.0.5.1", 5004)
    assert adapter.status()["sender"]["dst_port"] == 5004


def test_a_sender_that_hangs_up_on_start_keeps_its_destination(adapter):
    sender = FakeSender(adapter.path("run", "sender.ctl"))
    sender.unanswered.add("start")
    assert wait_for(lambda: adapter.status()["ptp"]["locked"], seconds=15)

    status, answer = adapter.patch("/api/v1/sender", {"active": True, "dst_port": 5006})
    assert status == 500
    assert "sender control socket" in answer["error"]
    assert sender.destination == ("239.0.5.1", 5004)


def test_a_start_whose_reply_is_lost_is_stopped_while_the_sender_is_not_enabled(adapter):
    sender = FakeSender(adapter.path("run", "sender.ctl"))
    sender.unanswered.add("start")
    assert wait_for(lambda: adapter.status()["ptp"]["locked"], seconds=15)

    status, answer = adapter.patch("/api/v1/sender", {"active": True})
    assert status == 500
    assert "sender control socket" in answer["error"]
    assert wait_for(lambda: "stop" in sender.commands, seconds=5)
    assert not sender.state["sending"]
    assert adapter.status()["sender"]["enabled"] is False


def test_an_enabled_sender_starts_again_after_a_change_that_failed(adapter):
    sender = FakeSender(adapter.path("run", "sender.ctl"))
    assert wait_for(lambda: adapter.status()["ptp"]["locked"], seconds=15)
    assert adapter.patch("/api/v1/sender", {"active": True})[0] == 200

    sender.failed_starts = 1
    status, answer = adapter.patch("/api/v1/sender", {"active": True, "dst_port": 5006})
    assert status == 500
    assert "did not start sending" in answer["error"]
    # The PATCH stopped the sender, but its activation stands: the clock worker starts it again.
    assert wait_for(lambda: sender.commands.count("start 37 1") == 3, seconds=5)
