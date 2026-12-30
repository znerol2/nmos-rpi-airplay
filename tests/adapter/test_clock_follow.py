"""The adapter follows the clock with its sender, in strict and in fallback mode. Holdover lasts
2 s here, so each test walks its sequence in about 35 s with the real poll and settle rules."""

import re
import threading

from harness import FakeSender, pmc_reply, wait_for

OTHER = "667788.fffe.99aabb"


def sdp_version(status):
    return int(re.search(r"^o=- \d+ (\d+) ", status["sender"]["sdp"], re.M)[1])


def names_own_clock(status):
    return "a=ts-refclk:localmac=00-00-5E-00-53-21" in status["sender"]["sdp"]


def start_while_the_grandmaster_changes(adapter):
    """Starts a slow sender on a valid clock. A new grandmaster shows while it starts."""
    sender = FakeSender(adapter.path("run", "sender.ctl"))
    sender.start_delay_s = 1.5
    assert wait_for(lambda: adapter.status()["ptp"]["locked"], seconds=15)
    threading.Timer(0.5, adapter.script, ("pmc", pmc_reply(grandmaster=OTHER))).start()
    status, answer = adapter.patch("/api/v1/sender", {"active": True})
    assert status == 200, answer
    assert "start 37 1" in sender.commands
    return sender


def test_strict_stops_on_a_clock_change_and_starts_again_when_it_is_valid(strict_adapter):
    sender = start_while_the_grandmaster_changes(strict_adapter)
    assert wait_for(lambda: "stop" in sender.commands, seconds=3)
    assert wait_for(lambda: "start 37 2" in sender.commands, seconds=20)
    version = sdp_version(strict_adapter.status())

    strict_adapter.script("pmc", pmc_reply(port_state="LISTENING", grandmaster=OTHER))
    assert wait_for(lambda: strict_adapter.status()["ptp"]["state"] == "invalid", seconds=6)
    assert wait_for(lambda: sender.commands.count("stop") == 2, seconds=2)
    status = strict_adapter.status()
    assert (status["sender"]["enabled"], status["sender"]["active"]) == (True, False)
    assert sdp_version(status) == version

    strict_adapter.script("pmc", pmc_reply(grandmaster=OTHER))
    assert wait_for(lambda: sender.commands.count("start 37 2") == 2, seconds=20)
    assert sdp_version(strict_adapter.status()) == version


def test_fallback_keeps_sending_and_its_sdp_names_the_clock_it_follows(fallback_adapter):
    sender = start_while_the_grandmaster_changes(fallback_adapter)
    status = fallback_adapter.status()
    assert names_own_clock(status) and status["sender"]["clock"] == "internal"
    version = sdp_version(status)
    assert wait_for(lambda: "start 37 2" in sender.commands, seconds=20)
    status = fallback_adapter.status()
    assert status["sender"]["clock"] == "ptp" and sdp_version(status) > version
    version = sdp_version(status)

    fallback_adapter.script("pmc", pmc_reply(port_state="LISTENING", grandmaster=OTHER))
    assert wait_for(lambda: fallback_adapter.status()["ptp"]["state"] == "invalid", seconds=6)
    assert wait_for(lambda: names_own_clock(fallback_adapter.status()), seconds=2)
    status = fallback_adapter.status()
    assert status["sender"]["clock"] == "internal" and sdp_version(status) > version
    version = sdp_version(status)

    fallback_adapter.script("pmc", pmc_reply(grandmaster=OTHER))
    assert wait_for(lambda: fallback_adapter.status()["sender"]["clock"] == "ptp", seconds=20)
    status = fallback_adapter.status()
    assert "a=ts-refclk:ptp=IEEE1588-2008:66-77-88-FF-FE-99-AA-BB:127" in status["sender"]["sdp"]
    assert sdp_version(status) > version
    assert "stop" not in sender.commands
    assert [c for c in sender.commands if c.startswith("start")] == ["start 37 1", "start 37 2"]


def test_fallback_restarts_the_sender_on_a_new_utc_offset(fallback_adapter):
    sender = FakeSender(fallback_adapter.path("run", "sender.ctl"))
    assert wait_for(lambda: fallback_adapter.status()["ptp"]["locked"], seconds=15)
    assert fallback_adapter.patch("/api/v1/sender", {"active": True})[0] == 200

    fallback_adapter.script("pmc", pmc_reply(utc_offset=38))
    assert wait_for(lambda: "start 38 2" in sender.commands, seconds=20)
    switches = [c for c in sender.commands if c.split()[0] in ("start", "stop")]
    assert switches == ["start 37 1", "stop", "start 38 2"]


def test_fallback_stops_while_the_clock_is_pulled_in_and_starts_below_1_ms(fallback_adapter):
    sender = FakeSender(fallback_adapter.path("run", "sender.ctl"))
    assert wait_for(lambda: fallback_adapter.status()["ptp"]["locked"], seconds=15)
    assert fallback_adapter.patch("/api/v1/sender", {"active": True})[0] == 200
    fallback_adapter.script("pmc", pmc_reply(port_state="LISTENING"))
    assert wait_for(lambda: fallback_adapter.status()["ptp"]["state"] == "invalid", seconds=6)

    # Only the pull-in changes from here on: the state stays invalid and the generation stays 1.
    fallback_adapter.script("pmc", pmc_reply(offset=1_200_000))
    assert wait_for(lambda: "stop" in sender.commands, seconds=4)
    fallback_adapter.script("pmc", pmc_reply(offset=900_000))
    assert wait_for(lambda: sender.commands.count("start 37 1") == 2, seconds=4)
    assert fallback_adapter.status()["ptp"]["state"] == "invalid"
