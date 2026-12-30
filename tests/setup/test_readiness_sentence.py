"""The readiness sentence that answers "is the gateway working?": one case per row of the ladder,
the pairs that test its order, and what it says before login."""

import pytest

from gateway_client import setup_fields
from markup import ready

APPLYING = "The gateway is applying the last change, so the audio stops for a moment."
CHANGE_FAILED = "The last change failed to apply. Check the values and save again."
NO_STATUS = "The gateway reports no status. It may be starting or stopped."
OUT_OF_DATE = "The gateway's status is out of date."
LINK_DOWN = "The Ethernet link is down, so no audio reaches the AES67 network."
NOT_LOCKED = "The PTP clock isn't locked."
SERVICE_STOPPED = "The audio service has stopped, so no audio reaches the AES67 network."
AIRPLAY_STOPPED = "AirPlay has stopped, so phones can't play to Studio speakers."
NOT_SENDING = "The AES67 sender is on but doesn't send, so no audio reaches the AES67 network."
ROUTE_FAILED = "The analog output route didn't apply."
WAITING = "Waiting for the PTP clock. This usually takes under a minute after a start or a save."
STARTING = "The gateway is starting. This usually takes under a minute after a start or a save."
HOLDOVER = "The PTP clock is in holdover until the grandmaster is back."
INTERNAL = "The AES67 sender runs on the gateway's internal clock until PTP locks again."
NMOS_MISSING = "The NMOS registry isn't found, so controllers that use it can't see the gateway."
HOT = "The board is hot."
PART = "The gateway reports only part of its status."
ROUTE_UNKNOWN = "The analog output route is unknown."
SENDER_OFF = "The AES67 sender is off in the NMOS controller."
SENDING = "The AES67 sender is sending."
REGISTRY_URL = "http://192.0.2.5:8010"

ACTIVATING = {"unit": "activating"}
LISTENING = {"port_state": "LISTENING"}
NOT_REGISTERED = {"nmos": {"registry": ""}}


@pytest.fixture
def gateway(gateway):
    gateway.set_up(registry_url=REGISTRY_URL)
    gateway.cookie = gateway.log_in()
    return gateway


def readiness(gateway, logged_in=True):
    return ready(gateway.get(cookie=gateway.cookie if logged_in else None).text)


@pytest.mark.parametrize(
    "changes, expected",
    [
        # One case for each failed area and for the route.
        ({"board": {"eth_speed_mbps": 0}}, ("Not ready", "fail", LINK_DOWN)),
        ({"ptp": {"state": "invalid"}, "sender": {"active": False}},
         ("Not ready", "fail", NOT_LOCKED)),
        ({"gateway": {"unit": "inactive"}}, ("Not ready", "fail", SERVICE_STOPPED)),
        ({"gateway": {"unit": "failed"}}, ("Not ready", "fail", SERVICE_STOPPED)),
        ({"airplay": {"unit": "inactive"}}, ("Not ready", "fail", AIRPLAY_STOPPED)),
        ({"sender": {"active": False}}, ("Not ready", "fail", NOT_SENDING)),
        ({"route": {"applied": "mixed"}}, ("Not ready", "fail", ROUTE_FAILED)),
        # The AirPlay line starts whenever the gateway does, so the sender and NMOS lines never
        # come first.
        ({"gateway": ACTIVATING, "ptp": LISTENING}, ("Starting", "sync", WAITING)),
        ({"gateway": ACTIVATING}, ("Starting", "sync", STARTING)),
        # A warning.
        ({"ptp": {"state": "holdover"}}, ("Check", "warn", HOLDOVER)),
        ({"ptp": {"state": "invalid"}, "sender": {"clock": "internal", "clock_mode": "fallback"}},
         ("Check", "warn", INTERNAL)),
        ({"sender": {"clock": "internal"}}, ("Check", "warn", INTERNAL)),
        (NOT_REGISTERED, ("Check", "warn", NMOS_MISSING)),
        ({"board": {"temperature_c": 85}}, ("Check", "warn", HOT)),
        # A line the page can't read.
        ({"ptp": {"state": None}}, ("Unknown", "", PART)),
        ({"route": {"applied": "unknown"}}, ("Unknown", "", ROUTE_UNKNOWN)),
        ({"route": {"applied": None}}, ("Unknown", "", ROUTE_UNKNOWN)),
        # Ready, with the sender off or sending.
        ({"sender": {"enabled": False, "active": False}}, ("Ready", "off", SENDER_OFF)),
        ({}, ("Ready", "ok", "Studio iPad is playing; the AES67 sender is sending.")),
        ({"airplay": {"client": ""}},
         ("Ready", "ok", "AirPlay is playing; the AES67 sender is sending.")),
        ({"airplay": {"state": "idle", "client": ""}}, ("Ready", "ok", SENDING)),
        # Strict mode without the clock fails after the start, and starts during it.
        ({"ptp": {"state": "invalid"}, "sender": {"active": False, "clock_mode": "strict"}},
         ("Not ready", "fail", NOT_LOCKED)),
        ({"gateway": ACTIVATING, "ptp": {"state": "invalid"},
          "sender": {"active": False, "clock_mode": "strict"}},
         ("Starting", "sync", WAITING)),
        # Pairs: the ladder ranks fail, sync, warn, then Unknown.
        ({"gateway": ACTIVATING, "board": {"eth_speed_mbps": 0}},
         ("Not ready", "fail", LINK_DOWN)),
        ({"board": {"eth_speed_mbps": 0}, "ptp": {"state": "invalid"},
          "sender": {"active": False}},
         ("Not ready", "fail", LINK_DOWN)),
        ({"gateway": ACTIVATING, "ptp": LISTENING, "board": {"temperature_c": 85}},
         ("Starting", "sync", WAITING)),
        ({"ptp": {"state": "holdover"}, "route": {"applied": "unknown"}},
         ("Check", "warn", HOLDOVER)),
        ({"gateway": ACTIVATING, "route": {"applied": "unknown"}},
         ("Starting", "sync", STARTING)),
        ({"board": {"eth_speed_mbps": 0}, "route": {"applied": None}},
         ("Not ready", "fail", LINK_DOWN)),
        ({"ptp": {"state": None}, "sender": {"enabled": False, "active": False}},
         ("Unknown", "", PART)),
        ({"gateway": ACTIVATING, "ptp": {"port_state": "SLAVE", "state": None}},
         ("Starting", "sync", WAITING)),
    ],
)  # fmt: skip
def test_each_row_gives_its_word_state_and_sentence(gateway, changes, expected):
    gateway.write_status(**changes)
    word, state, sentence = readiness(gateway)
    assert (word, state, sentence) == expected
    assert not (word == "Ready" and state == "warn")


def test_a_missing_or_stale_status_gives_no_status(gateway):
    assert readiness(gateway) == ("No status", "off", NO_STATUS)
    gateway.write_status(age=20)
    assert readiness(gateway) == ("No status", "off", OUT_OF_DATE)


@pytest.mark.parametrize("state", ["activating", "deactivating"])
def test_a_running_apply_beats_a_stale_file_which_follows_as_a_paragraph(gateway, state):
    gateway.write_status(age=20)
    gateway.set_apply_state(state)
    page = gateway.get(cookie=gateway.cookie).text
    assert ready(page) == ("Applying", "sync", APPLYING)
    assert "<p>The gateway&#x27;s status is out of date.</p>" in page


def test_a_start_the_unit_hasnt_taken_up_yet_counts_as_applying(gateway):
    gateway.write_status()
    gateway.post("/save", setup_fields(page_password=None, ap_password="", airplay_name="Lounge"),
                 cookie=gateway.cookie)  # fmt: skip
    gateway.set_apply_state("inactive", changed_us=1)
    assert readiness(gateway) == ("Applying", "sync", APPLYING)


def test_a_failed_apply_beats_the_status_rows(gateway):
    gateway.write_status(gateway={"unit": "inactive"})
    gateway.set_apply_state("failed")
    assert readiness(gateway) == ("Change failed", "fail", CHANGE_FAILED)


def test_before_login_hidden_lines_still_set_the_word(gateway):
    gateway.write_status(board={"eth_speed_mbps": 0})
    assert readiness(gateway, logged_in=False) == ("Not ready", "fail", LINK_DOWN)
    gateway.write_status(**NOT_REGISTERED)
    assert readiness(gateway, logged_in=False) == ("Check", "warn", NMOS_MISSING)


def test_before_login_no_sentence_names_an_address_or_the_client(gateway):
    gateway.write_status()
    sentence = readiness(gateway, logged_in=False)[2]
    assert sentence == "AirPlay is playing; the AES67 sender is sending."
    gateway.write_status(**NOT_REGISTERED)
    assert "192.0.2" not in readiness(gateway, logged_in=False)[2]
