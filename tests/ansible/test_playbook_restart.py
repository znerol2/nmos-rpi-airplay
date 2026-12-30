"""ansible/device.yml and when it restarts the gateway: after a failed run, a changed identity or
settings, and never for an operator who turned the gateway off."""

import os

from fake_board import restarts
from playbook_support import HOME, identity_env, install
from release import run_playbook


def test_a_run_after_a_failed_one_restarts_the_gateway(board):
    assert install(board, "one")[0] == 0
    board.model("Raspberry Pi 5 Model B Rev 1.0")
    assert install(board, "two")[0] != 0
    board.settings({"aes67_sink_driver": "stock"})
    assert install(board, "two")[0] == 0
    with open("/run/aes67-gateway/release") as f:
        assert f.read().strip() == os.path.realpath(os.path.join(HOME, "current"))
    assert len(restarts()) == 2


def test_the_mac_follows_the_serial_whatever_the_address_mode(board):
    assert install(board, "one")[0] == 0
    assert "GATEWAY_MAC=02:aa:67:b2:c3:d4\n" in identity_env()
    assert "GATEWAY_LAN_IP=192.0.2.21\n" in identity_env()
    status, output, _ = install(board, "one", host={"gateway_lan_ip": "dhcp"})
    assert status == 0, output
    assert "GATEWAY_MAC=02:aa:67:b2:c3:d4\n" in identity_env()
    assert "GATEWAY_LAN_IP=dhcp\n" in identity_env()
    assert "GATEWAY_GW" not in identity_env()


def test_the_airplay_name_can_differ_from_the_gateway_name(board):
    status, output, _ = install(board, "one", host={"gateway_airplay_name": "Kitchen"})
    assert status == 0, output
    assert 'GATEWAY_AIRPLAY_NAME="Kitchen"\n' in identity_env()
    assert "GATEWAY_NAME=rpi4-airplay-b2c3d4\n" in identity_env()


def test_the_restart_does_not_wait_for_the_units(board):
    # A blocking restart inside a unit that runs before the namespace unit waits for ever.
    assert install(board, "one")[0] == 0
    assert restarts() == ["--no-block restart aes67-netns.service aes67-ptp.service"]


def test_a_changed_settings_file_restarts_the_gateway(board):
    assert install(board, "one")[0] == 0
    board.settings({"aes67_sender_ptime_us": 125})
    release = os.path.join(board.base, "one.tar.gz")
    assert run_playbook(board.inventory(release))[0] == 0
    assert len(restarts()) == 2


def test_a_new_identity_restarts_the_gateway(board):
    assert install(board, "one")[0] == 0
    release = os.path.join(board.base, "one.tar.gz")
    assert run_playbook(board.inventory(release, gateway_lan_ip="192.0.2.22"))[0] == 0
    assert len(restarts()) == 2


def test_an_operator_who_turns_the_gateway_off_keeps_it_off(board):
    assert install(board, "one")[0] == 0
    os.unlink(os.path.join(HOME, "enabled"))
    assert install(board, "two")[0] == 0
    assert not os.path.exists(os.path.join(HOME, "enabled"))
