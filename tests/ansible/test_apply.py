"""ansible/apply.yml, which the appliance runs as root at each boot and after each save on the
setup page: the host name, the gateway's identity and settings, the maintenance user's key, the
reset file. The playbook runs against the test container after
appliance.yml, with the page's folder, the boot folder and the mounts in the board's temporary
folder."""

import os
import subprocess

import pytest

from apply_support import (
    AUTHORIZED,
    IDENTITY,
    SSH_KEY,
    SSH_LINK,
    STATIC,
    apply,  # noqa: F401 (apply is a fixture)
    node_settings,
    read,
)
from fake_board import NO_UNIT, ap_calls, hostnames, restarts, write
from helpers import REPO

HOST_KEY = "ssh/ssh_host_ed25519_key"


def read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


def test_a_gateway_that_isnt_set_up_gets_a_host_name_and_no_identity(apply, board):
    status, output, _ = apply()
    assert status == 0, output
    assert read(os.path.join(board.etc, "hostname")) == "rpi3-airplay-b2c3d4\n"
    assert not os.path.exists(IDENTITY), output
    assert not os.path.exists(AUTHORIZED)
    assert restarts() == ["--no-block disable --now ssh.service"]


def test_the_running_host_name_follows_the_name_file_when_that_changes(apply, board):
    assert apply()[0] == 0
    assert hostnames() == ["rpi3-airplay-b2c3d4"]
    assert apply()[0] == 0
    assert hostnames() == ["rpi3-airplay-b2c3d4"]
    # Avahi announces the host name it started with, so it restarts once, with the new name.
    assert ap_calls().count("systemctl --no-block try-restart avahi-daemon.service") == 1


def test_a_board_without_avahi_still_gets_its_host_name(apply, board):
    write(NO_UNIT, "")
    status, output, _ = apply()
    assert status == 0, output
    assert hostnames() == ["rpi3-airplay-b2c3d4"]
    assert "systemctl --no-block try-restart avahi-daemon.service" in ap_calls()


def test_a_static_address_gives_the_identity_and_the_settings_the_page_names(apply, board):
    board.page(
        address=STATIC,
        airplay_name="Kitchen",
        nmos_label="Kitchen node",
        registry_url="http://192.0.2.9:8010",
        ptp_domain=0,
        ptime_us=125,
        clock_mode="fallback",
    )
    status, output, _ = apply()
    assert status == 0, output
    identity = read(IDENTITY)
    assert "GATEWAY_LAN_IP=192.0.2.21\nGATEWAY_GW=192.0.2.254\n" in identity
    assert "GATEWAY_MAC=02:aa:67:b2:c3:d4\n" in identity
    assert 'GATEWAY_AIRPLAY_NAME="Kitchen"\n' in identity
    settings = node_settings()
    assert settings["label"] == "Kitchen node"
    assert (settings["registry_address"], settings["registry_port"]) == ("192.0.2.9", 8010)
    assert settings["aes67_ptp_domain"] == 0
    assert settings["aes67_sender_ptime_us"] == 125
    assert settings["aes67_clock_mode"] == "fallback"
    assert settings["aes67_airplay_interface"] == "wlan0"
    assert settings["http_port"] == 3212
    assert [line for line in restarts() if "restart" in line] == [
        "--no-block restart aes67-netns.service aes67-ptp.service"
    ]


def test_a_second_apply_of_the_same_settings_changes_nothing(apply, board):
    board.page(address=STATIC, ssh_key=SSH_KEY)
    assert apply()[0] == 0
    status, output, changed = apply()
    assert (status, changed) == (0, 0), output
    assert len([line for line in restarts() if "restart" in line]) == 1


def test_dhcp_gives_an_identity_without_a_router_and_the_default_settings(apply, board):
    board.page(address="dhcp", airplay_on_ethernet=True)
    status, output, _ = apply()
    assert status == 0, output
    identity = read(IDENTITY)
    assert "GATEWAY_LAN_IP=dhcp\n" in identity
    assert "GATEWAY_GW" not in identity
    assert 'GATEWAY_AIRPLAY_NAME="rpi3-airplay-b2c3d4"\n' in identity
    settings = node_settings()
    assert settings["label"] == "AirPlay AES67 gateway"
    assert settings["aes67_airplay_interface"] == ""
    assert "aes67_ptp_domain" not in settings and "registry_address" not in settings


def test_a_key_goes_to_a_root_owned_file_and_switches_ssh_on(apply, board):
    board.page(ssh_key=SSH_KEY)
    status, output, _ = apply()
    assert status == 0, output
    assert read(AUTHORIZED) == SSH_KEY + "\n"
    # The maintenance user can't swap the file or its folder, and has no folder of its own for it.
    for path, mode in ((AUTHORIZED, 0o644), (os.path.dirname(AUTHORIZED), 0o755)):
        info = os.stat(path)
        assert (info.st_uid, info.st_gid, info.st_mode & 0o7777) == (0, 0, mode), path
    assert not os.path.exists("/home/gateway/.ssh")
    assert os.path.islink(SSH_LINK)
    assert "--no-block enable --now ssh.service" in restarts()


def test_without_a_key_the_old_key_goes_and_ssh_stops(apply, board):
    board.page(ssh_key=SSH_KEY)
    assert apply()[0] == 0
    board.page()
    assert apply()[0] == 0
    assert not os.path.exists(AUTHORIZED)
    assert not os.path.lexists(SSH_LINK)
    assert restarts()[-1] == "--no-block disable --now ssh.service"


@pytest.mark.parametrize("name", ["Kit\nchen", "{{ 1 + 1 }}", 'a"b', "a$b"])
def test_a_name_the_check_refuses_stops_the_apply_before_anything_is_written(apply, board, name):
    board.page(address=STATIC, airplay_name=name)
    status, output, _ = apply()
    assert status != 0
    assert "airplay_name" in output
    assert not os.path.exists(IDENTITY)
    assert restarts() == []


def test_percent_quote_semicolon_and_hash_land_in_the_files_as_they_are(apply, board):
    name = "Studio %s ' ; # kitchen"
    board.page(address=STATIC, airplay_name=name, nmos_label=name)
    status, output, _ = apply()
    assert status == 0, output
    assert f'GATEWAY_AIRPLAY_NAME="{name}"\n' in read(IDENTITY)
    assert node_settings()["label"] == name
    command = ["python3", "-I", f"{REPO}/scripts/aes67-settings.py", "identity"]
    read_back = subprocess.run(command + ["/etc/aes67-gateway"], capture_output=True, text=True)
    assert read_back.returncode == 0, read_back.stderr


def test_a_reset_file_resets_the_gateway_and_keeps_the_host_key(apply, board):
    board.page(address=STATIC, nmos_label="Kitchen node", ssh_key=SSH_KEY)
    assert apply()[0] == 0
    host_key = read_bytes(os.path.join(board.data, HOST_KEY))
    write(os.path.join(board.gateway_state, "gateway-state.json"), "{}\n")
    reset = os.path.join(board.boot, "reset")
    write(reset, "")
    status, output, _ = apply()
    assert status == 0, output
    assert not os.path.exists(reset)
    assert os.listdir(board.setup_state) == []
    assert os.listdir(board.gateway_state) == []
    assert read_bytes(os.path.join(board.data, HOST_KEY)) == host_key
    assert not os.path.exists(IDENTITY)
    assert node_settings()["label"] == "AirPlay AES67 gateway"
    # A running gateway would otherwise keep its old identity until the next boot, and its last
    # save could bring back the state.
    assert restarts().count("stop aes67-netns.service") == 1
    assert apply()[0] == 0
    assert restarts().count("stop aes67-netns.service") == 1


def test_a_key_makes_the_host_key_once_on_the_data_partition(apply, board):
    board.page(ssh_key=SSH_KEY)
    assert apply()[0] == 0
    key = os.path.join(board.data, HOST_KEY)
    first = read_bytes(key)
    for path, mode in ((key, 0o600), (os.path.dirname(key), 0o700)):
        info = os.stat(path)
        assert (info.st_uid, info.st_gid, info.st_mode & 0o7777) == (0, 0, mode), path
    board.page(ssh_key=SSH_KEY, nmos_label="Kitchen node")
    assert apply()[0] == 0
    assert read_bytes(key) == first
