"""The node against one mock adapter that the tests in this module share."""

import os
import time

import pytest

from gateway import GMID, STOP, Gateway, http, wait_for

SDP = (
    "v=0\r\no=- 1 1 IN IP4 10.0.0.9\r\ns=test\r\nt=0 0\r\nm=audio 5004 RTP/AVP 97\r\n"
    "c=IN IP4 239.1.2.3/32\r\na=rtpmap:97 L24/48000/2\r\na=ptime:1\r\n"
    "a=source-filter: incl IN IP4 239.1.2.3 10.0.0.9\r\n"
    "a=ts-refclk:ptp=IEEE1588-2008:00-11-22-FF-FE-33-44-55:127\r\na=mediaclk:direct=0\r\n"
)
OTHER_GROUP_SDP = SDP.replace("239.1.2.3", "239.1.2.4")
ACTIVATE = {
    "master_enable": True,
    "activation": {"mode": "activate_immediate"},
    "transport_file": {"type": "application/sdp", "data": SDP},
}


def version(resource):
    """An IS-04 version, "<seconds>:<nanoseconds>", as a pair that sorts in time order."""
    seconds, nanoseconds = resource["version"].split(":")
    return int(seconds), int(nanoseconds)


def start_sender(node, **params):
    body = {"master_enable": True, "activation": {"mode": "activate_immediate"}}
    return node.staged(dict(body, transport_params=[params]), "sender")


@pytest.fixture(scope="module")
def node(node_binary, tmp_path_factory):
    log_path = os.path.join(os.environ["SCRATCH"], "node", "node.log")
    gateway = Gateway(node_binary, str(tmp_path_factory.mktemp("node")), log_path)
    # A route saved before a restart, which the adapter still reports at the next start.
    gateway.start(saved={"route": "rx"}, prepare=lambda g: g.mock("/mock/route", {"route": "rx"}))
    yield gateway
    gateway.stop()


@pytest.fixture(autouse=True)
def clean_mock(node):
    """Each test starts with a valid clock, no injected failure, and no stream."""
    node.mock("/mock/fail", {"sender": None, "receiver": None, "route": None})
    node.mock("/mock/ptp", {"state": "valid", "gmid": GMID})
    node.mock("/mock/sender", {"clock": "ptp"})
    node.staged(STOP)
    node.staged(STOP, "sender")


def test_node_api_answers(node):
    status, root = http("GET", node.node_port, "/x-nmos/node/v1.3/")
    assert status == 200
    assert "receivers/" in root
    receivers = node.receivers()
    assert len(receivers) == 1
    assert receivers[0]["format"] == "urn:x-nmos:format:audio"


def test_start_applies_the_saved_route_even_when_the_adapter_reports_it(node):
    # The adapter's route can be left over from before a restart, so the node applies the saved one.
    assert node.logged("event=resume route=rx", seconds=30)


def test_failed_receiver_activation_is_refused(node):
    node.mock("/mock/fail", {"receiver": "no receiver today"})
    status, _ = node.staged(ACTIVATE)
    assert status >= 500
    assert node.active()["master_enable"] is False
    assert node.mock_status()["receiver"]["active"] is False
    # The node refused because the adapter answered with the injected error, not for another reason.
    assert node.logged("no receiver today")


def test_receiver_activation_reaches_the_adapter(node):
    status, _ = node.staged(ACTIVATE)
    assert status == 200
    mock_status = node.mock_status()
    assert mock_status["receiver"]["active"] is True
    assert mock_status["receiver"]["multicast_ip"] == "239.1.2.3"
    active = node.active()
    assert active["master_enable"] is True
    assert active["transport_params"][0]["multicast_ip"] == "239.1.2.3"
    assert active["transport_params"][0]["destination_port"] == 5004


def test_by_default_the_receiver_accepts_a_125_us_stream(node):
    # This node runs without aes67_receiver_ptimes_us, as an installed gateway does.
    sdp = SDP.replace("a=ptime:1\r\n", "a=ptime:0.125\r\n")
    status, body = node.staged(
        dict(ACTIVATE, transport_file={"type": "application/sdp", "data": sdp})
    )
    assert status == 200, body
    assert node.mock_status()["receiver"]["active"] is True


def test_a_retuned_receiver_stays_active_while_the_adapter_replaces_it(node):
    status, _ = node.staged(ACTIVATE)
    assert status == 200
    # The adapter's status shows the receiver inactive while it replaces it.
    node.mock("/mock/slow", {"receiver": 3})
    retune = dict(ACTIVATE, transport_file={"type": "application/sdp", "data": OTHER_GROUP_SDP})
    status, _ = node.staged(retune)
    assert status == 200
    # A few polls after the change
    time.sleep(3)
    assert node.active()["master_enable"] is True


def test_the_transport_file_is_the_sdp_from_the_adapter_status(node):
    status, _ = start_sender(node, destination_ip="239.69.150.250")
    assert status == 200
    sdp = node.mock_status()["sender"]["sdp"]
    assert "c=IN IP4 239.69.150.250/32" in sdp
    assert node.transport_file() == sdp


def test_a_new_grandmaster_reaches_the_clock_list_and_the_transport_file(node):
    node.mock("/mock/ptp", {"gmid": "02-00-00-FF-FE-00-00-07"})
    assert wait_for(lambda: node.clock("clk1")["gmid"] == "02-00-00-ff-fe-00-00-07")
    assert "02-00-00-FF-FE-00-00-07:127" in node.transport_file()


def test_in_holdover_the_source_keeps_the_ptp_clock(node):
    node.mock("/mock/ptp", {"state": "holdover"})
    assert wait_for(lambda: node.clock("clk1")["locked"] is False)
    assert node.resource("source")["clock_name"] == "clk1"


def test_a_sender_stopped_by_the_clock_rules_stays_activated(node):
    status, _ = start_sender(node)
    assert status == 200
    node.mock("/mock/sender", {"sending": False})
    # A few polls after the stop
    time.sleep(3)
    active = node.active("sender")
    assert active["master_enable"] is True
    assert active["transport_params"][0]["rtp_enabled"] is True
    assert node.resource("sender")["subscription"]["active"] is True
    assert node.saved()["sender"]["master_enable"] is True


def test_the_source_and_the_sender_follow_the_clock_that_the_sdp_names(node):
    before = version(node.resource("sender"))
    node.mock("/mock/ptp", {"state": "invalid"})
    node.mock("/mock/sender", {"clock": "internal"})
    assert wait_for(lambda: "a=ts-refclk:localmac=" in node.transport_file())
    assert wait_for(lambda: node.resource("source")["clock_name"] == "clk0")
    assert node.clock("clk1")["locked"] is False
    on_own_clock = version(node.resource("sender"))
    assert on_own_clock > before
    node.mock("/mock/ptp", {"state": "valid"})
    node.mock("/mock/sender", {"clock": "ptp"})
    assert wait_for(lambda: "a=ts-refclk:ptp=" in node.transport_file())
    assert wait_for(lambda: node.resource("source")["clock_name"] == "clk1")
    assert version(node.resource("sender")) > on_own_clock


def test_a_local_route_change_shows_in_the_channel_map(node):
    node.mock("/mock/route", {"route": "none"})
    assert wait_for(lambda: node.analog_inputs() == [None, None]), node.analog_inputs()


def test_the_sender_publishes_the_bound_source_port(node):
    status, _ = start_sender(node, destination_port=5006)
    assert status == 200
    params = node.active("sender")["transport_params"][0]
    assert params["destination_port"] == 5006
    # The mock's sender socket is bound to this port.
    assert params["source_port"] == 49152


def test_the_constraint_sets_name_the_tested_profile(node):
    labels = {
        kind: [
            s["urn:x-nmos:cap:meta:label"] for s in node.resource(kind)["caps"]["constraint_sets"]
        ]
        for kind in ("receiver", "sender")
    }
    profile = "Stereo L24 at 48 kHz, {} packet time, multicast"
    assert labels == {
        "receiver": [profile.format("1 ms"), profile.format("125 µs")],
        "sender": [profile.format("1 ms")],
    }
