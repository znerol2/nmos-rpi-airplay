"""The status writer's file sources: the AirPlay state and volume, the registration, the link
speed and the temperature."""

import os

from fake_gateway import run_cycles


def test_a_tab_in_the_airplay_name_is_dropped(gateway):
    gateway.write("run/airplay-state", "state=playing\nname=Studio\tiPad\n")
    assert run_cycles(gateway)["airplay"]["client"] == "StudioiPad"


def test_no_airplay_state_file_means_idle(gateway):
    os.unlink(gateway.folder / "run" / "airplay-state")
    assert run_cycles(gateway)["airplay"] == {
        "unit": "active",
        "state": "idle",
        "client": "",
        "volume_db": -12.0,
    }


def test_the_volume_comes_from_its_own_file(gateway):
    gateway.write("run/airplay-volume", "volume_db=-12.5\n")
    assert run_cycles(gateway)["airplay"]["volume_db"] == -12.5


def test_no_volume_file_gives_a_null_volume(gateway):
    os.unlink(gateway.folder / "run" / "airplay-volume")
    assert run_cycles(gateway)["airplay"]["volume_db"] is None


def test_a_bad_volume_gives_null_and_a_log_line_and_the_other_keys_still_read(gateway, capsys):
    gateway.write("run/airplay-volume", "volume_db=loud\n")
    airplay = run_cycles(gateway)["airplay"]
    assert airplay == {
        "unit": "active",
        "state": "playing",
        "client": "Studio iPad",
        "volume_db": None,
    }
    assert "AirPlay volume" in capsys.readouterr().err


def test_a_link_speed_read_error_gives_null(gateway):
    os.unlink(gateway.folder / "sys/class/net/ptpmv0/speed")
    os.mkdir(gateway.folder / "sys/class/net/ptpmv0/speed")
    assert run_cycles(gateway)["board"]["eth_speed_mbps"] is None


def test_a_missing_registration_file_gives_a_null_registry(gateway):
    os.unlink(gateway.folder / "run" / "nmos-registration")
    assert run_cycles(gateway)["nmos"]["registry"] is None


def test_an_unreadable_registration_file_gives_a_null_registry(gateway):
    os.unlink(gateway.folder / "run" / "nmos-registration")
    os.mkdir(gateway.folder / "run" / "nmos-registration")
    assert run_cycles(gateway)["nmos"]["registry"] is None


def test_an_empty_registration_line_gives_an_empty_registry(gateway):
    gateway.write("run/nmos-registration", "\n")
    assert run_cycles(gateway)["nmos"]["registry"] == ""


def test_the_link_speed_comes_from_eth0_without_the_macvlan(gateway):
    net = gateway.folder / "sys/class/net"
    os.rename(net / "ptpmv0", net / "eth0")
    gateway.write("sys/class/net/eth0/speed", "1000\n")
    assert run_cycles(gateway)["board"]["eth_speed_mbps"] == 1000


def test_a_link_that_is_down_has_speed_0(gateway):
    gateway.write("sys/class/net/ptpmv0/speed", "-1\n")
    assert run_cycles(gateway)["board"]["eth_speed_mbps"] == 0
