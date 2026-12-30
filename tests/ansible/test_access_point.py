"""The access-point role as the apply runs it: the profile, the captive answer, the page name,
the country and the checks of the page's values. Image time is in test_access_point_image.py, the
start and the firewall in test_access_point_start.py."""

import os

import pytest

from access_point_run import (
    APPLY_PLAY,
    CAPTIVE,
    FIREWALL,
    KEYFILE,
    NAME,
    REGDOM,
    SETUP,
    UP,
    read_connection,
    run,  # noqa: F401 (run is a fixture)
)


def test_before_setup_the_access_point_is_open_and_answers_every_name(run):
    status, output, _ = run.apply()
    assert status == 0, output
    connection = read_connection()
    assert connection.get_string("wifi", "ssid") == "rpi4-airplay-b2c3d4"
    assert [connection.get_string("wifi", key) for key in ("mode", "band")] == ["ap", "bg"]
    assert connection.get_integer("wifi", "channel") == 6
    assert connection.get_string("ipv4", "method") == "shared"
    assert not connection.has_group("wifi-security")
    assert os.stat(KEYFILE).st_mode & 0o777 == 0o600
    with open(CAPTIVE) as f:
        assert f.read() == "address=/#/10.42.0.1\n"
    assert not os.path.exists(REGDOM)


def test_after_setup_it_is_wpa2_with_the_password_and_the_captive_answer_is_gone(run):
    assert run.apply()[0] == 0
    status, output, _ = run.apply({**SETUP, "ssid": "Room;1", "ap_password": " pass\\word;1"})
    assert status == 0, output
    connection = read_connection()
    assert connection.get_string("wifi", "ssid") == "Room;1"
    # The password has a leading space, a backslash and a semicolon.
    assert connection.get_string("wifi-security", "psk") == " pass\\word;1"
    assert connection.get_string("wifi-security", "key-mgmt") == "wpa-psk"
    for key, value in (("proto", "rsn"), ("pairwise", "ccmp"), ("group", "ccmp")):
        assert connection.get_string_list("wifi-security", key) == [value]
    assert connection.get_integer("wifi-security", "pmf") == 1
    assert connection.get_integer("connection", "autoconnect-retries") == 0
    assert os.stat(KEYFILE).st_mode & 0o777 == 0o600
    assert not os.path.exists(CAPTIVE)


def test_the_page_name_resolves_to_the_gateway_before_and_after_setup(run):
    for settings in (None, SETUP):
        assert run.apply(settings)[0] == 0
        with open(NAME) as f:
            assert f.read() == "address=/rpi.internal/10.42.0.1\n"
        assert os.stat(NAME).st_mode & 0o777 == 0o644


def test_after_an_open_setup_the_access_point_stays_open_and_the_captive_answer_is_gone(run):
    status, output, _ = run.apply({k: v for k, v in SETUP.items() if k != "ap_password"})
    assert status == 0, output
    assert not read_connection().has_group("wifi-security")
    assert not os.path.exists(CAPTIVE)


def test_internet_without_a_wifi_password_leaves_the_firewall_isolated(run):
    settings = {k: v for k, v in SETUP.items() if k != "ap_password"}
    assert run.apply({**settings, "internet": True})[0] == 0
    with open(FIREWALL) as f:
        assert "udp sport" not in f.read()


def test_the_name_defaults_to_the_gateway_name_after_setup(run):
    assert run.apply(SETUP)[0] == 0
    assert read_connection().get_string("wifi", "ssid") == "rpi4-airplay-b2c3d4"


def test_a_value_with_template_syntax_or_a_newline_comes_out_as_text(run):
    settings = {**SETUP, "ssid": "{{ 1 + 1 }}", "ap_password": "line one\nline two"}
    status, output, _ = run.apply(settings)
    assert status == 0, output
    connection = read_connection()
    assert connection.get_string("wifi", "ssid") == "{{ 1 + 1 }}"
    assert connection.get_string("wifi-security", "psk") == "line one\nline two"


def test_the_country_goes_to_the_module_option_and_to_iw(run):
    assert run.apply(SETUP)[0] == 0
    with open(REGDOM) as f:
        assert f.read() == "options cfg80211 ieee80211_regdom=GB\n"
    calls = run.calls()
    # Last, so that a failure of the radio's country can't keep the new profile from loading.
    assert calls.index("iw reg set GB") > calls.index(UP)


@pytest.mark.parametrize(
    "bad", [{"country": "GB\noptions"}, {"country": "gb"}, {"ap_password": "short"}]
)
def test_a_bad_country_or_password_stops_the_apply_before_it_writes(run, bad):
    status, output, _ = run.apply({**SETUP, **bad})
    assert status != 0 and "the country must be" in output, output
    assert not os.path.exists(KEYFILE) and not os.path.exists(REGDOM)


def test_the_apply_without_the_page_fact_fails_and_writes_nothing(run):
    # A fact that is missing must not read as a gateway that is not set up.
    status, output, _ = run.play(APPLY_PLAY.replace("FACTS", ""))
    assert status != 0 and "must set the page fact" in output, output
    assert not os.path.exists(KEYFILE) and not os.path.exists(CAPTIVE)


def test_a_reset_returns_to_an_open_access_point_in_the_world_domain(run):
    assert run.apply(SETUP)[0] == 0
    assert run.apply()[0] == 0
    assert not read_connection().has_group("wifi-security")
    assert os.path.exists(CAPTIVE)
    assert not os.path.exists(REGDOM)
    assert run.calls().count("iw reg set 00") == 1
