"""scripts/aes67-settings.py: the AirPlay name and interface, and the PTP domain."""

import os
import re
import shlex

import pytest

from helpers import REPO
from release import IDENTITY
from settings_cli import gateway, run


@pytest.mark.parametrize("name", ["Kitchen", "Küche 1", "it's a name"])
def test_an_airplay_name_needs_not_hold_the_id(tmp_path, name):
    status, out, err = gateway(tmp_path, {}, IDENTITY.replace('"rpi-airplay-123abc"', f'"{name}"'))
    assert status == 0, err
    assert f"AIRPLAY_NAME={shlex.quote(name)}\n" in out


@pytest.mark.parametrize(
    "name", ['rpi-123abc "x"', "rpi-123abc\\", "rpi-123abc\tx", "rpi-123abc\x1bx"], ids=repr
)
def test_an_airplay_name_that_would_break_shairport_conf_is_refused(tmp_path, name):
    status, _, err = gateway(tmp_path, {}, IDENTITY.replace('"rpi-airplay-123abc"', f'"{name}"'))
    assert status == 2
    assert "GATEWAY_AIRPLAY_NAME" in err


def test_the_ptp_domain_and_the_airplay_interface_have_defaults(tmp_path):
    status, out, err = gateway(tmp_path, {})
    assert status == 0, err
    assert "PTPDOM=127\n" in out
    assert "AIRPLAY_IF=''\n" in out


def test_the_ptp_domain_and_the_airplay_interface_come_from_settings_json(tmp_path):
    settings = {"aes67_ptp_domain": 0, "aes67_airplay_interface": "wlan0"}
    status, out, err = gateway(tmp_path, settings)
    assert status == 0, err
    assert "PTPDOM=0\n" in out
    assert "AIRPLAY_IF=wlan0\n" in out


@pytest.mark.parametrize(
    "settings, message",
    [
        ({"aes67_ptp_domain": 128}, "aes67_ptp_domain is 128"),
        ({"aes67_ptp_domain": -1}, "aes67_ptp_domain is -1"),
        ({"aes67_ptp_domain": "0"}, 'aes67_ptp_domain is "0"'),
        ({"aes67_airplay_interface": 'wlan0"'}, "aes67_airplay_interface is"),
        ({"aes67_airplay_interface": "a" * 16}, "aes67_airplay_interface is"),
    ],
    ids=["too high", "negative", "text", "quote", "too long"],
)
def test_a_domain_or_interface_it_cant_use_is_refused_by_name(tmp_path, settings, message):
    status, _, err = gateway(tmp_path, settings)
    assert status == 2
    assert message in err


def test_the_ptp_domain_alone_is_read_for_ptp4l(tmp_path):
    (tmp_path / "settings.json").write_text('{"aes67_ptp_domain": 5}')
    assert run("ptp-domain", str(tmp_path)) == (0, "5\n", "")


def test_the_readme_example_shows_a_mac_made_from_the_serial():
    with open(os.path.join(REPO, "README.md")) as f:
        readme = f.read()
    example = dict(re.findall(r"^(GATEWAY_(?:MAC|ID))=(\S+)$", readme, re.M))
    gid = example["GATEWAY_ID"]
    assert example["GATEWAY_MAC"] == f"02:aa:67:{gid[0:2]}:{gid[2:4]}:{gid[4:6]}"
    text = " ".join(readme.split())
    assert "and the MAC follow the LAN address" not in text
    assert "different multicast groups and MACs" not in text
