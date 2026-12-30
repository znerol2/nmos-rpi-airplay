"""The setup form: every field is checked before anything is written, and a valid form writes the
settings, then the page password, and starts the apply once."""

import html
import json
import os
import re
import stat

import pytest

from gateway_client import AP_PASSWORD, PAGE_PASSWORD, ed25519_key, setup_fields
from test_forms_cli import GOOD, check

REFUSED = 'must not hold control characters or any of " \\ { } $ `.'


def error_at(text, field):
    """The error shown at a field, or None."""
    match = re.search(f'id="e-{field}">([^<]*)<', text)
    return match and html.unescape(match[1])


def test_the_form_asks_for_the_required_fields_and_warns_about_plain_http(gateway):
    response = gateway.get("/")
    assert response.status == 200
    for name in ("country", "ap_password", "address", "ip", "router", "page_password"):
        assert f'name="{name}"' in response.text
    assert 'name="internet"' not in response.text
    assert "Plain HTTP: anyone in range can read what you type here" in response.text
    assert "Wi-Fi password (optional)" in response.text
    assert "Leave it empty to keep the network open." in response.text
    assert "restarts" in response.text


@pytest.mark.parametrize(
    "field, error",
    [
        ("country", "Wi-Fi country is missing."),
        ("address", "Ethernet address is missing."),
        ("page_password", "Page password is missing."),
    ],
)
def test_a_missing_field_is_refused_and_nothing_is_written(gateway, field, error):
    response = gateway.post("/setup", setup_fields(**{field: None}))
    assert response.status == 400
    assert error_at(response.text, field) == error
    assert gateway.files() == []
    assert gateway.calls() == []


def test_every_bad_field_shows_its_own_error_at_once(gateway):
    fields = setup_fields(country="GBR", ip="192.0.2.300", ssid=" ")
    response = gateway.post("/setup", fields)
    assert response.status == 400
    assert "Check the highlighted fields." in response.text
    assert response.text.count('class="error"') == 3
    assert error_at(response.text, "country") == "Wi-Fi country must be two letters, such as GB."
    assert error_at(response.text, "ip") == (
        "IPv4 address must be four numbers from 0 to 255 with dots, such as 192.0.2.10."
    )
    assert error_at(response.text, "ssid") == "Network name must hold more than spaces."


@pytest.mark.parametrize("character", ['"', "\\", "{", "}", "$", "`", "\n", "\x07", "\u202e"])
@pytest.mark.parametrize(
    "field, label",
    [
        ("ap_password", "Wi-Fi password"),
        ("ssid", "Network name"),
        ("airplay_name", "AirPlay name"),
        ("nmos_label", "NMOS label"),
    ],
)
def test_each_refused_character_is_refused_in_free_text(gateway, field, label, character):
    response = gateway.post("/setup", setup_fields(**{field: f"Studio{character}One"}))
    assert response.status == 400
    assert error_at(response.text, field) == f"{label} {REFUSED}"
    assert gateway.files() == []


def test_the_page_password_may_hold_any_character(gateway):
    gateway.set_up(page_password='page"{$}`\\pass')
    assert gateway.files() == ["password", "settings.json"]


def test_the_file_check_still_refuses_a_form_field_and_a_refused_character(tmp_path):
    assert check(tmp_path, {**GOOD, "ap_open": "on"}).returncode == 1
    assert check(tmp_path, {**GOOD, "airplay_name": "Studio$One"}).returncode == 1


def test_a_semicolon_in_the_name_of_the_network_is_refused(gateway):
    # NetworkManager reads a name of digits and semicolons as a list of bytes.
    response = gateway.post("/setup", setup_fields(ssid="12;"))
    assert response.status == 400
    assert error_at(response.text, "ssid") == "Network name must not hold a semicolon."
    assert gateway.files() == []


@pytest.mark.parametrize(
    "key, error",
    [
        ('command="sh" ' + ed25519_key(), f"SSH public key {REFUSED}"),
        ("ssh-ed25519 not-base64!", "SSH public key holds a key that isn't base64."),
        (
            "ssh-ed25519",
            "SSH public key must be one public key line, such as ssh-ed25519 AAAA… name.",
        ),
        (ed25519_key() + "\n" + ed25519_key(), f"SSH public key {REFUSED}"),
        (
            ed25519_key().replace("ssh-ed25519", "ssh-rsa", 1),
            "SSH public key holds a key that isn't ssh-rsa.",
        ),
    ],
    ids=["options", "bad-base64", "no-key", "two-lines", "wrong-type"],
)
def test_a_bad_ssh_key_is_refused(gateway, key, error):
    response = gateway.post("/setup", setup_fields(ssh_key=key))
    assert response.status == 400
    assert error_at(response.text, "ssh_key") == error
    assert gateway.files() == []


@pytest.mark.parametrize(
    "field, value, error",
    [
        ("ptp_domain", "\u0668", "PTP domain must be a number from 0 to 127."),
        ("airplay_name", " ", "AirPlay name must hold more than spaces."),
    ],
)
def test_a_number_or_name_that_only_looks_right_is_refused(gateway, field, value, error):
    response = gateway.post("/setup", setup_fields(**{field: value}))
    assert response.status == 400
    assert error_at(response.text, field) == error
    assert gateway.files() == []


def test_setup_waits_for_the_running_apply(gateway):
    gateway.set_apply_state("activating")
    response = gateway.post("/setup", setup_fields())
    assert response.status == 409
    assert "Save again in a minute" in response.text
    assert gateway.files() == []
    assert gateway.calls() == []


def test_a_valid_setup_writes_both_files_and_starts_the_apply_once(gateway):
    gateway.set_up()
    assert gateway.files() == ["password", "settings.json"]
    for name in gateway.files():
        mode = os.stat(os.path.join(gateway.folder, name)).st_mode
        assert stat.S_IMODE(mode) == 0o600
        assert PAGE_PASSWORD not in gateway.read(name)
    assert json.loads(gateway.read("settings.json")) == {
        "country": "GB",
        "ap_password": AP_PASSWORD,
        "address": {"ip": "192.0.2.10", "router": "192.0.2.1"},
        "airplay_name": "Studio speakers",
        "ptp_domain": 127,
        "ptime_us": 1000,
        "clock_mode": "strict",
        "internet": False,
        "airplay_on_ethernet": False,
        "ssh_key": ed25519_key(),
    }
    assert gateway.calls() == ["--no-block start aes67-apply.service"]


def test_a_setup_without_a_wifi_password_is_accepted_and_the_network_stays_open(gateway):
    gateway.set_up(ap_password=None)
    assert "ap_password" not in json.loads(gateway.read("settings.json"))


@pytest.mark.parametrize(
    "field, value, error",
    [
        ("ssh_key", "ssh-ed25519 AAAA… name", "SSH public key holds a key that isn't base64."),
        ("ptp_domain", "9" * 4301, "PTP domain must be a number from 0 to 127."),
    ],
    ids=["a non-ASCII key", "thousands of digits"],
)
def test_a_value_python_cant_read_gets_its_error_not_a_dropped_reply(gateway, field, value, error):
    response = gateway.post("/setup", setup_fields(**{field: value}))
    assert response.status == 400
    assert error_at(response.text, field) == error
