"""The messages after setup and after a save: how to rejoin the Wi-Fi network, and where the page
is now."""

import html
import socket

import pytest

from gateway_client import setup_fields

SAVED = "The gateway restarts with the new settings, so the audio stops for a moment."
LOG_IN_AGAIN = " Log in again with the new page password."


def message(response):
    assert response.status == 200, response.text
    return html.unescape(response.text)


def addresses():
    name = socket.gethostname()
    return (
        f"Then open this page at http://rpi.internal/, http://{name}.local/ or http://10.42.0.1/."
    )


def test_the_message_after_an_open_setup_says_to_join_again_if_needed(gateway):
    text = message(gateway.post("/setup", setup_fields(ap_password=None)))
    rejoin = f"If your phone leaves the Wi-Fi network {socket.gethostname()}, join it again."
    assert f"The gateway restarts with these settings. {rejoin} {addresses()}" in text


def test_the_message_after_a_setup_with_a_password_names_the_network(gateway):
    text = message(gateway.post("/setup", setup_fields(ssid="Studio net")))
    rejoin = "Join the Wi-Fi network Studio net again with its new password."
    assert f"The gateway restarts with these settings. {rejoin} {addresses()}" in text


@pytest.mark.parametrize(
    "changes, added",
    [
        ({"airplay_name": "Lounge"}, ""),
        ({"ssid": "Studio net"}, " Join the Wi-Fi network Studio net again."),
        (
            {"ap_password": "other-secret-42"},
            " Join the Wi-Fi network {name} again with its new password.",
        ),
        ({"ap_password": "", "ap_open": "on"}, " Join the Wi-Fi network {name} again."),
        ({"airplay_name": "Lounge", "page_password": "new-page-secret"}, LOG_IN_AGAIN),
        (
            {"ssid": "Studio net", "page_password": "new-page-secret"},
            " Join the Wi-Fi network Studio net again." + LOG_IN_AGAIN,
        ),
    ],
    ids=["name", "network-name", "wifi-password", "open-network", "page-password", "both"],
)
def test_the_message_after_a_save_says_what_to_do_again(gateway, changes, added):
    gateway.set_up()
    fields = setup_fields(page_password=None)
    fields.update(changes)
    text = message(gateway.post("/save", fields, cookie=gateway.log_in()))
    expected = SAVED + added.format(name=socket.gethostname())
    assert f"<p>{expected}</p>" in text
