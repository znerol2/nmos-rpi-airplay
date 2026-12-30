"""The connections and the route that the node saved, replayed at its next start."""

import time

from gateway import STOP, wait_for

SAVED_SENDER = {
    "master_enable": True,
    "transport_params": [
        {
            "destination_ip": "239.69.150.250",
            "destination_port": 5004,
            "source_ip": "auto",
            "rtp_enabled": True,
        }
    ],
    "activation": {"mode": "activate_immediate"},
}


def test_a_saved_route_stays_saved_until_the_adapter_applies_it(launch):
    gateway = launch(
        saved={"route": "rx"},
        prepare=lambda g: g.mock("/mock/fail", {"route": "no route today"}),
    )

    def refused_twice():
        assert gateway.saved().get("route") == "rx"
        with open(gateway.log_path) as f:
            return f.read().count("event=route_failed route=rx") >= 2

    # The replay tries the route again 5 s after a refusal, and the saved route stays meanwhile.
    assert wait_for(refused_twice, 15)
    gateway.mock("/mock/fail", {"route": None})
    assert wait_for(lambda: gateway.mock_status()["route"]["desired"] == "rx", 15)
    assert wait_for(lambda: gateway.analog_inputs() == ["input_network"] * 2)
    assert gateway.saved()["route"] == "rx"


def test_an_operator_stop_ends_the_sender_replay(launch):
    # Without a valid clock, the adapter refuses a sender start, so the replay keeps trying.
    gateway = launch(
        saved={"sender": SAVED_SENDER},
        prepare=lambda g: g.mock("/mock/ptp", {"state": "invalid"}),
    )
    assert gateway.logged("HTTP 409", seconds=15)
    status, _ = gateway.staged(STOP, "sender")
    assert status == 200
    gateway.mock("/mock/ptp", {"state": "valid"})
    # Longer than the replay's wait between two tries.
    time.sleep(7)
    assert gateway.mock_status()["sender"]["active"] is False
    assert gateway.saved()["sender"]["master_enable"] is False


def test_a_restart_without_a_change_leaves_the_saved_state_as_it_was(launch):
    gateway = launch()
    status, _ = gateway.staged(SAVED_SENDER, "sender")
    assert status == 200
    assert wait_for(lambda: gateway.saved().get("sender", {}).get("master_enable"))
    with open(gateway.state_path) as f:
        before = f.read()
    gateway.stop()
    # The sender binds a new socket at its next start.
    gateway.start(prepare=lambda g: g.mock("/mock/sender", {"src_port": 49153}))
    assert gateway.logged("event=resume endpoint=sender", seconds=15)
    assert wait_for(lambda: gateway.active("sender")["transport_params"][0]["source_port"] == 49153)
    # Longer than the poller's period, so a save of the new port would be done by now.
    time.sleep(3)
    with open(gateway.state_path) as f:
        assert f.read() == before
    assert "source_port" not in before


def test_a_saved_source_port_from_an_older_node_still_replays(launch):
    params = [dict(SAVED_SENDER["transport_params"][0], source_port=49152)]
    gateway = launch(saved={"sender": dict(SAVED_SENDER, transport_params=params)})
    assert gateway.logged("event=resume endpoint=sender", seconds=15)
    assert gateway.mock_status()["sender"]["active"] is True
    assert wait_for(lambda: "source_port" not in gateway.saved()["sender"]["transport_params"][0])
