"""The status view's area lines: the rule for each line's value, state and action, and the
actions that name no domain before login."""

import pytest

from markup import area_lines
from status_helpers import REGISTRY_URL, gateway, store_setting, view  # noqa: F401

WAITING_ACTION = (
    "If this takes more than 2 minutes, check that a grandmaster runs on PTP domain 127."
)
WAITING_ACTION_PUBLIC = (
    "If this takes more than 2 minutes, check that a grandmaster runs on the gateway's PTP domain."
)
HOLDOVER_ACTION = (
    "The grandmaster is gone, and the clock runs on its own for now. Check the grandmaster and"
    " its network cable."
)
INTERNAL_CLOCK_ACTION = (
    "The sender keeps sending on the gateway's internal clock, so receivers can drift. Check the"
    " grandmaster and its network cable."
)
NOT_LOCKED_ACTION = (
    "Check the Ethernet cable, then check that a grandmaster runs on PTP domain 127."
)
NOT_LOCKED_ACTION_PUBLIC = (
    "Check the Ethernet cable, then check that a grandmaster runs on the gateway's PTP domain."
)
RESTARTS_ITSELF = (
    "This often follows a save or a crash, and the gateway restarts it by itself. If it stays"
    " stopped for more than a minute, unplug the gateway and plug it back in."
)
DRIFT_ACTION = "Receivers can drift until the PTP clock locks again."
NOT_SENDING_ACTION = (
    "The NMOS controller turned the sender on, but it doesn't send. If this lasts more than a"
    " minute, unplug the gateway and plug it back in."
)
REGISTRY_ACTION = (
    f"Check that the registry at {REGISTRY_URL} runs and that the media network reaches it."
)
LINK_DOWN_ACTION = "Check the Ethernet cable and the switch port."
HOT_ACTION = "Give the gateway more air, or move it out of the sun."
ROUTE_NOT_APPLIED = (
    "The last route change didn't apply. Set the route again in the NMOS controller."
)
HIDDEN = {
    "ok": "",
    "sync": "In progress: ",
    "off": "Off: ",
    "warn": "Warning: ",
    "fail": "Failed: ",
}


ACTIVATING = {"unit": "activating"}
AREA_CASES = [
    # AirPlay.
    ("AirPlay", {"gateway": {"unit": "inactive"}}, ("fail", "Audio service stopped", RESTARTS_ITSELF)),
    ("AirPlay", {"gateway": {"unit": "failed"}}, ("fail", "Audio service stopped", RESTARTS_ITSELF)),
    ("AirPlay", {"gateway": {"unit": "deactivating"}}, ("fail", "Audio service stopped", RESTARTS_ITSELF)),
    ("AirPlay", {"gateway": ACTIVATING}, ("sync", "Starting", "")),
    ("AirPlay", {"airplay": {"unit": "inactive"}}, ("fail", "AirPlay stopped", RESTARTS_ITSELF)),
    ("AirPlay", {"airplay": {"unit": "failed"}}, ("fail", "AirPlay stopped", RESTARTS_ITSELF)),
    ("AirPlay", {}, ("ok", "Playing from Studio iPad", "")),
    ("AirPlay", {"airplay": {"client": ""}}, ("ok", "Playing", "")),
    ("AirPlay", {"airplay": {"state": "idle", "client": ""}}, ("ok", "Ready", "")),
    ("AirPlay", {"airplay": {"unit": "running"}}, ("", "Unknown", "")),
    # AES67 sender.
    ("AES67 sender", {"gateway": ACTIVATING}, ("sync", "Waits for the PTP clock", "")),
    ("AES67 sender", {}, ("ok", "Sending", "")),
    ("AES67 sender", {"sender": {"clock": "internal"}},
     ("warn", "Sending on internal clock", DRIFT_ACTION)),
    ("AES67 sender", {"sender": {"enabled": False}}, ("ok", "Sending", "")),
    ("AES67 sender", {"sender": {"clock_mode": None}}, ("ok", "Sending", "")),
    ("AES67 sender", {"sender": {"enabled": False, "active": False}}, ("off", "Off", "")),
    ("AES67 sender", {"ptp": {"state": "invalid"}, "sender": {"active": False}},
     ("fail", "Stopped: waits for the PTP clock", "")),
    ("AES67 sender", {"sender": {"active": False}}, ("fail", "On, not sending", NOT_SENDING_ACTION)),
    ("AES67 sender",
     {"ptp": {"state": "invalid"}, "sender": {"active": False, "clock_mode": "fallback"}},
     ("fail", "On, not sending", NOT_SENDING_ACTION)),
    ("AES67 sender", {"sender": {"active": 1}}, ("", "Unknown", "")),
    # PTP clock.
    ("PTP clock", {"gateway": ACTIVATING, "ptp": {"port_state": "LISTENING"}},
     ("sync", "Waiting for the PTP clock", WAITING_ACTION)),
    ("PTP clock", {"gateway": ACTIVATING, "ptp": {"port_state": None}},
     ("sync", "Waiting for the PTP clock", WAITING_ACTION)),
    ("PTP clock", {"gateway": ACTIVATING, "ptp": {"state": None}},
     ("sync", "Waiting for the PTP clock", WAITING_ACTION)),
    ("PTP clock", {"gateway": ACTIVATING, "ptp": {"state": "invalid"}},
     ("sync", "Waiting for the PTP clock", WAITING_ACTION)),
    ("PTP clock", {"gateway": ACTIVATING}, ("ok", "Locked", "")),
    ("PTP clock", {"gateway": ACTIVATING, "ptp": {"state": "holdover"}},
     ("warn", "Holdover", HOLDOVER_ACTION)),
    ("PTP clock", {"gateway": ACTIVATING, "ptp": {"port_state": "slave"}},
     ("", "Unknown", "")),
    ("PTP clock", {}, ("ok", "Locked", "")),
    ("PTP clock", {"ptp": {"state": "holdover"}}, ("warn", "Holdover", HOLDOVER_ACTION)),
    ("PTP clock", {"ptp": {"state": "invalid"}, "sender": {"clock": "internal"}},
     ("warn", "Not locked", INTERNAL_CLOCK_ACTION)),
    ("PTP clock", {"ptp": {"state": "invalid"}, "sender": {"active": False}},
     ("fail", "Not locked", NOT_LOCKED_ACTION)),
    ("PTP clock", {"ptp": {"state": "locked"}}, ("", "Unknown", "")),
    # NMOS.
    ("NMOS", {"gateway": ACTIVATING}, ("sync", "Starting", "")),
    ("NMOS", {}, ("ok", "Registered", "")),
    ("NMOS", {"nmos": {"registry": ""}}, ("warn", "Not registered", REGISTRY_ACTION)),
    ("NMOS", {"nmos": {"registry": None}}, ("", "Unknown", "")),
    # Network.
    ("Network", {}, ("ok", "Link up, 100 Mbit/s", "")),
    ("Network", {"board": {"eth_speed_mbps": 1000}}, ("ok", "Link up, 1 Gbit/s", "")),
    ("Network", {"board": {"eth_speed_mbps": 2500}}, ("ok", "Link up, 2.5 Gbit/s", "")),
    ("Network", {"board": {"eth_speed_mbps": 0}}, ("fail", "Link down", LINK_DOWN_ACTION)),
    ("Network", {"board": {"eth_speed_mbps": None}}, ("", "Unknown", "")),
    ("Network", {"board": {"eth_speed_mbps": True}}, ("", "Unknown", "")),
    # Board.
    ("Board", {"board": {"temperature_c": 82}}, ("warn", "Hot, 82 °C", HOT_ACTION)),
    ("Board", {"board": {"temperature_c": 80}}, ("warn", "Hot, 80 °C", HOT_ACTION)),
]  # fmt: skip


@pytest.mark.parametrize("area, changes, expected", AREA_CASES)
def test_each_area_rule_gives_its_value_state_and_action(gateway, area, changes, expected):
    gateway.write_status(**changes)
    line = area_lines(view(gateway))[area]
    state, value, action = expected
    assert (line.state, line.value, line.action) == expected
    assert line.hidden == HIDDEN.get(state, "")
    assert line.bold == (state in ("warn", "fail"))


def test_nmos_without_a_registry_setting_found_none(gateway):
    store_setting(gateway, "registry_url", None)
    gateway.write_status(nmos={"registry": ""})
    line = area_lines(view(gateway))["NMOS"]
    assert (line.state, line.hidden, line.value, line.action) == (
        "off", "Off: ", "No registry found", ""
    )  # fmt: skip


@pytest.mark.parametrize("temperature", [79.9, None, "hot"])
def test_the_board_line_shows_only_while_it_warns(gateway, temperature):
    gateway.write_status(board={"temperature_c": temperature})
    assert "Board" not in area_lines(view(gateway))


@pytest.mark.parametrize(
    "changes, expected",
    [
        ({"gateway": ACTIVATING, "ptp": {"port_state": "LISTENING"}}, WAITING_ACTION_PUBLIC),
        ({"ptp": {"state": "invalid"}, "sender": {"active": False}}, NOT_LOCKED_ACTION_PUBLIC),
    ],
)
def test_before_login_and_without_a_domain_the_actions_name_no_domain(gateway, changes, expected):
    gateway.write_status(**changes)
    assert area_lines(view(gateway, logged_in=False))["PTP clock"].action == expected
    gateway.write_status(**{**changes, "ptp": {**changes.get("ptp", {}), "domain": None}})
    assert area_lines(view(gateway))["PTP clock"].action == expected
