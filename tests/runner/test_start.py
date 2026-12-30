"""A gateway that starts cleanly reports ready, and passes on its settings and its saved state.
The adapter's port is fixed, so this gateway runs alone, in its own module."""

import json
import os
import time
import urllib.request

import pytest

from release import Release


@pytest.fixture(scope="module")
def gateway(tmp_path_factory):
    """One gateway that started cleanly, shared by the tests that only read it. Its settings are
    pretty-printed JSON with the 125 us packet time and the fallback clock mode, and the state
    folder holds a saved state."""
    r = Release(str(tmp_path_factory.mktemp("gateway")))
    r.settings(
        {"aes67_sender_ptime_us": 125, "aes67_graph_quantum": 240, "aes67_clock_mode": "fallback"}
    )
    with open(os.path.join(r.state, "gateway-state.json"), "w") as f:
        f.write('{"route": "rx"}')
    r.start()
    status = r.wait()
    assert status is None and r.ready(), (status, r.journal())
    yield r
    r.stop()


def test_ready_after_the_route_is_set_and_the_node_answers(gateway):
    assert open(os.path.join(gateway.path, "ready")).read() == "--ready\n"
    with open(os.path.join(gateway.run, "route")) as f:
        assert f.read().strip() == "ap"
    with open(os.path.join(gateway.run, "run", "route-applied")) as f:
        assert f.read().strip() == "ap"


def test_settings_reach_the_sender_adapter_and_node(gateway):
    sender = gateway.calls("aes67-sender")[0].split()
    assert sender[sender.index("--ptime-us") + 1] == "125"
    assert sender[sender.index("--group") + 1] == "239.2.21.1"
    with open(os.path.join(gateway.run, "work", "gateway", "settings.json")) as f:
        node = json.load(f)
    assert (node["aes67_id"], node["aes67_name"]) == ("123abc", "rpi-airplay-123abc")
    assert node["host_addresses"] == ["192.0.2.21"]
    assert node["aes67_state_file"] == os.path.join(gateway.run, "state", "gateway-state.json")
    with open(os.path.join(gateway.run, "work", "gateway", "adapter.log")) as f:
        assert "Traceback" not in f.read()
    with urllib.request.urlopen("http://127.0.0.1:8090/api/v1/status", timeout=10) as r:
        assert json.load(r)["sender"]["clock_mode"] == "fallback"


def test_the_clock_is_read_through_the_read_only_socket(gateway):
    calls = gateway.calls("pmc")
    assert calls
    for call in calls:
        words = call.split()
        assert words[words.index("-s") + 1].endswith("/ptp/ptp4l.ro.sock"), call


def test_the_saved_state_comes_back_and_each_change_is_saved(gateway):
    runtime_state = os.path.join(gateway.run, "state", "gateway-state.json")
    with open(runtime_state) as f:
        assert f.read() == '{"route": "rx"}'
    with open(runtime_state, "w") as f:
        f.write('{"route": "none"}')
    saved = os.path.join(gateway.state, "gateway-state.json")
    for _ in range(50):
        if open(saved).read() == '{"route": "none"}':
            break
        time.sleep(0.2)
    assert open(saved).read() == '{"route": "none"}'


def test_the_receiver_log_stays_small(gateway):
    rx_log = os.path.join(gateway.run, "run", "rx.log")
    with open(rx_log, "ab") as f:
        f.write(b"x" * 5_000_000)
    for _ in range(50):
        if os.path.getsize(rx_log) == 0:
            break
        time.sleep(0.2)
    assert os.path.getsize(rx_log) == 0
