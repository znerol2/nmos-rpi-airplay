"""How a save settles the Wi-Fi password and the internet option, and where its errors show."""

import json

from gateway_client import AP_PASSWORD, setup_fields
from test_setup_form import error_at

NEEDS_PASSWORD = "Internet through Ethernet needs a Wi-Fi password."


def save(gateway, cookie, **changes):
    return gateway.post("/save", setup_fields(page_password=None, **changes), cookie=cookie)


def saved(gateway):
    return json.loads(gateway.read("settings.json"))


def test_open_network_removes_the_wifi_password_and_turns_internet_off(gateway):
    gateway.set_up()
    cookie = gateway.log_in()
    response = save(gateway, cookie, ap_password="", ap_open="on", internet="on")
    assert response.status == 200, response.text
    settings = saved(gateway)
    assert "ap_password" not in settings
    assert settings["internet"] is False


def test_open_network_refuses_a_typed_wifi_password(gateway):
    gateway.set_up()
    cookie = gateway.log_in()
    response = save(gateway, cookie, ap_password="other-secret-42", ap_open="on")
    assert response.status == 400
    expected = "New Wi-Fi password must be empty when Open network is ticked."
    assert error_at(response.text, "ap_password") == expected
    assert saved(gateway)["ap_password"] == AP_PASSWORD


def test_internet_needs_a_wifi_password_whether_saved_or_typed(gateway):
    gateway.set_up(ap_password=None)
    cookie = gateway.log_in()
    refused = save(gateway, cookie, ap_password=None, internet="on")
    assert refused.status == 400
    assert error_at(refused.text, "internet") == NEEDS_PASSWORD
    accepted = save(gateway, cookie, internet="on")
    assert accepted.status == 200, accepted.text
    assert saved(gateway)["internet"] is True


def test_a_router_error_shows_at_the_router(gateway):
    gateway.set_up()
    response = save(gateway, gateway.log_in(), router="198.51.100.1")
    assert response.status == 400
    expected = "Router must differ from the address and share its first three numbers."
    assert error_at(response.text, "router") == expected
    assert error_at(response.text, "ip") is None


def test_clearing_a_name_removes_its_setting(gateway):
    gateway.set_up(ssid="Studio net")
    response = save(gateway, gateway.log_in(), ssid="", airplay_name="")
    assert response.status == 200, response.text
    settings = saved(gateway)
    assert "ssid" not in settings
    assert "airplay_name" not in settings


def test_a_save_after_an_open_setup_keeps_the_network_open(gateway):
    gateway.set_up(ap_password=None)
    response = save(gateway, gateway.log_in(), ap_password=None, airplay_name="Hall")
    assert response.status == 200, response.text
    assert "ap_password" not in saved(gateway)
