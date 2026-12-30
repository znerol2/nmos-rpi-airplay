"""forms.py check FILE: the root step that applies the settings checks the file again with it
before it uses any value."""

import json
import os
import subprocess

import pytest

from gateway_client import ed25519_key
from helpers import REPO

FORMS = os.path.join(REPO, "setup", "forms.py")
GOOD = {
    "country": "DE",
    "ap_password": "wifi-secret-42",
    "address": "dhcp",
    "registry_url": "http://192.0.2.5:8010",
    "ptp_domain": 0,
    "ptime_us": 125,
    "clock_mode": "fallback",
    "internet": True,
    "airplay_on_ethernet": False,
}


def check(tmp_path, settings):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps(settings))
    return subprocess.run(
        ["python3", "-I", FORMS, "check", str(path)], capture_output=True, text=True
    )


def test_check_passes_a_good_file(tmp_path):
    result = check(tmp_path, GOOD)
    assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
    "field, value",
    [
        ("country", "germany"),
        ("ap_password", "short"),
        ("address", {"ip": "192.0.2.10", "router": "198.51.100.1"}),
        ("registry_url", "http://192.0.2.5:8010/x"),
        ("ptp_domain", 128),
        ("ptime_us", 250),
        ("clock_mode", "auto"),
        ("internet", "yes"),
        ("page_password", "not-a-setting"),
        ("address", {"ip": 3221225994, "router": 3221225985}),
        ("address", {"ip": True, "router": 2}),
        ("registry_url", "http://192.0.2.5:\u0668\u0660\u0661\u0660"),
        ("airplay_name", " "),
        ("nmos_label", "x" * 64),
        ("airplay_name", "{{ 1 + 1 }}"),
        ("ssh_key", 'command="sh" ' + ed25519_key()),
        ("internet", 1),
        ("ptp_domain", True),
    ],
)
def test_check_names_the_bad_field(tmp_path, field, value):
    settings = dict(GOOD, **{field: value})
    if value is None:
        del settings[field]
    result = check(tmp_path, settings)
    assert result.returncode == 1
    assert field in result.stderr


def test_check_passes_an_open_network_and_refuses_internet_on_it(tmp_path):
    open_network = {key: value for key, value in GOOD.items() if key != "ap_password"}
    assert check(tmp_path, {**open_network, "internet": False}).returncode == 0
    result = check(tmp_path, open_network)
    assert result.returncode == 1
    assert "Internet through Ethernet needs a Wi-Fi password." in result.stderr
