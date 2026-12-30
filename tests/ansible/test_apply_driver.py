"""ansible/apply.yml on each model: the image's modprobe hook loads the analog driver, so the
apply copies none and never reboots for one, and the settings file can't override the model. And
the access point that the apply writes."""

import glob
import json
import os

from apply_support import (
    FIREWALL,
    KEYFILE,
    REGDOM,
    STATIC,
    apply,  # noqa: F401 (apply is a fixture)
    read,
)
from board_state import PI4
from fake_board import ap_calls, restarts


def test_a_pi4_gets_the_patched_drivers_settings_without_a_copy_or_a_reboot(apply, board):
    board.model(PI4)
    board.page(address=STATIC)
    status, output, _ = apply()
    assert status == 0, output
    assert glob.glob("/lib/modules/**/snd-bcm2835*", recursive=True) == []
    assert [line for line in restarts() if line.endswith("reboot")] == []
    assert json.loads(read("/etc/aes67-gateway/sink-defaults.json"))["aes67_sink_tsched"] is True
    # The modprobe hook may fall back to the stock driver, whose settings are there too.
    stock = json.loads(read("/etc/aes67-gateway/sink-defaults-stock.json"))
    assert (stock["aes67_sink_periods"], stock["aes67_sink_headroom"]) == (3, 480)
    assert json.loads(read("/etc/aes67-gateway/sink-defaults-patched.json"))["aes67_sink_tsched"]


def test_the_settings_file_does_not_choose_the_appliances_driver(apply, board):
    board.model(PI4)
    board.settings({"aes67_sink_driver": "stock"})
    status, output, _ = apply()
    assert status == 0, output
    assert json.loads(read("/etc/aes67-gateway/sink-defaults.json"))["aes67_sink_tsched"] is True


def test_the_apply_writes_the_access_point_open_before_the_page_and_wpa2_after(apply, board):
    status, output, _ = apply()
    assert status == 0, output
    assert "[wifi-security]" not in read(KEYFILE)
    assert os.path.isfile(FIREWALL)
    assert "nmcli connection reload" in ap_calls()
    board.page(ap_password="pass-for-the-ap")
    status, output, _ = apply()
    assert status == 0, output
    keyfile = read(KEYFILE)
    assert "[wifi-security]" in keyfile and "psk=pass-for-the-ap" in keyfile


def test_a_failure_in_the_access_point_part_still_runs_its_handlers(apply, board):
    # A folder where the country's file belongs fails that task, after the profile was written.
    os.makedirs(REGDOM)
    board.page()
    status, output, _ = apply()
    assert status != 0
    assert os.path.exists(KEYFILE)
    assert "nmcli connection reload" in ap_calls()
