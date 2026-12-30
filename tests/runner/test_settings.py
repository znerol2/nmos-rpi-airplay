"""scripts/aes67-settings.py: one parser for identity.env and settings.json, which checks every
value before the gateway uses it."""

import pytest

from release import IDENTITY
from settings_cli import gateway


@pytest.mark.parametrize("indent", [None, 4], ids=["compact", "pretty"])
def test_compact_and_pretty_json_give_the_same_values(tmp_path, indent):
    status, out, err = gateway(tmp_path, {"aes67_sender_ptime_us": 125}, indent=indent)
    assert status == 0, err
    assert "TXPT=125\n" in out
    assert "GROUP=239.2.21.1\n" in out


def test_a_fresh_install_runs_the_c_receiver(tmp_path):
    status, out, err = gateway(tmp_path, {})
    assert status == 0, err
    assert "RXENG=c\n" in out


# nmos-cpp takes http_port only for a port that isn't set on its own.
def test_the_node_api_port_is_node_port_when_both_are_set(tmp_path):
    status, out, err = gateway(tmp_path, {"http_port": 3212, "node_port": 3213})
    assert status == 0, err
    assert "NODE_PORT=3213\n" in out


def test_the_tested_sink_settings_hold_until_settings_json_overrides_them(tmp_path):
    tested = {"aes67_sink_tsched": True, "aes67_sink_periods": 3}
    status, out, err = gateway(tmp_path, {"aes67_sink_periods": 2}, tested=tested)
    assert status == 0, err
    assert "SINK_TSCHED=true\n" in out
    assert "SINK_PERIODS=2\n" in out


def test_the_sink_settings_follow_the_driver_that_the_modprobe_hook_loaded(tmp_path):
    (tmp_path / "sink-defaults-stock.json").write_text('{"aes67_sink_periods": 3}')
    tested = {"aes67_sink_periods": 2}
    status, out, err = gateway(tmp_path, {}, tested=tested, loaded="stock")
    assert status == 0, err
    assert "SINK_PERIODS=3\n" in out
    assert "SINK_PERIODS=2\n" in gateway(tmp_path, {}, tested=tested)[1]


def test_a_tested_value_it_cant_use_is_refused_naming_its_file(tmp_path):
    status, _, err = gateway(tmp_path, {}, tested={"aes67_sink_tsched": 1})
    assert status == 2
    assert "sink-defaults.json: aes67_sink_tsched is 1" in err


def test_a_missing_sink_defaults_file_stops_the_gateway(tmp_path):
    status, _, err = gateway(tmp_path, {}, tested=None)
    assert status == 2
    assert "can't read" in err
    assert "sink-defaults.json" in err


@pytest.mark.parametrize(
    "settings, message",
    [
        ({"aes67_sender_ptime_us": 500}, "aes67_sender_ptime_us is 500"),
        ({"aes67_sink_tsched": 1}, "aes67_sink_tsched is 1"),
        ({"aes67_clock_mode": "ipmx"}, 'aes67_clock_mode is "ipmx"'),
    ],
    ids=["packet time", "a number for a switch", "clock mode"],
)
def test_a_value_it_cant_use_is_refused_by_name(tmp_path, settings, message):
    status, _, err = gateway(tmp_path, settings)
    assert status == 2
    assert message in err


@pytest.mark.parametrize(
    "settings, identity, message",
    [
        ({"host_address": "192.0.2.99"}, IDENTITY, 'host_address is "192.0.2.99"'),
        ({}, IDENTITY + "GATEWAY_GROUP=239.9.9.1\n", "GATEWAY_GROUP 239.9.9.1 differs"),
        ({}, IDENTITY.replace("NAME=rpi-airplay-123abc", "NAME=old"), "GATEWAY_NAME old"),
    ],
    ids=["address in settings.json", "group", "name without the ID"],
)
def test_identity_values_that_disagree_are_refused(tmp_path, settings, identity, message):
    status, _, err = gateway(tmp_path, settings, identity)
    assert status == 2
    assert message in err
