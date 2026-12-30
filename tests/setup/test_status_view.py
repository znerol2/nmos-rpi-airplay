"""The status view at the root: its parts and their order before and after login, the
disclosures, the volume line and the opt-in refresh."""

import os
import socket

import pytest

from gateway_client import setup_fields
from markup import area_lines, disclosures, list_lines
from status_helpers import gateway, in_order, view  # noqa: F401

AREAS = ["PTP clock", "AirPlay", "AES67 sender", "NMOS", "Network"]
NAMES = ["Network name (Wi-Fi)", "AirPlay name", "NMOS label", "Media IP address", "Sends to",
         "NMOS registry"]  # fmt: skip
FORMAT = ["Format", "Audio service", "Temperature"]


def test_before_login_the_view_holds_the_public_parts_in_order(gateway):
    page = view(gateway, logged_in=False)
    assert in_order(
        page, '<p class="ready', 'class="hint meta"', '<dl class="areas">', "<h3>Playback</h3>",
        '<svg class="flow h"', "<dt>Volume</dt>", "<dt>AirPlay name</dt>",
        "<dt>Network name (Wi-Fi)</dt>", "<h3>More after login</h3>",
        "Log in to see addresses, diagnostics and settings.",
        '<a class="primary" href="/login">Log in</a>',
    )  # fmt: skip
    assert list(area_lines(page)) == AREAS[:3]
    assert list_lines(page) == {
        "Volume": ("", "60 % (−12 dB), set on the AirPlay sender"),
        "AirPlay name": ("", "Studio speakers"),
        "Network name (Wi-Fi)": ("", socket.gethostname()),
    }
    for hidden in ("Studio iPad", "192.0.2", "239.2", "Registered", "NMOS", "Link up", "Board"):
        assert hidden not in page
    assert 'name="password"' not in page
    assert "<nav" not in page
    assert "<details" not in page


def test_after_login_the_view_holds_every_area_playback_and_two_disclosures(gateway):
    page = view(gateway)
    assert list(area_lines(page)) == AREAS
    assert in_order(page, '<p class="ready', 'class="hint meta"', '<dl class="areas">',
                    "<h3>Playback</h3>", '<svg class="flow h"', "<dt>Volume</dt>",
                    "<summary>Names and addresses</summary>",
                    "<summary>Format and system</summary>")  # fmt: skip
    # The setup started the apply, so the last change shows.
    assert disclosures(page) == {
        "Names and addresses": (False, NAMES),
        "Format and system": (False, [*FORMAT, "Last change"]),
    }
    shown = list_lines(page)
    assert shown["Volume"] == ("", "60 % (−12 dB), set on Studio iPad")
    assert shown["Network name (Wi-Fi)"] == ("", socket.gethostname())
    assert shown["NMOS label"] == ("", socket.gethostname())
    assert shown["Media IP address"] == ("", "192.0.2.10 (fixed)")
    assert shown["Sends to"] == ("", "239.2.10.1:5004")
    assert shown["NMOS registry"] == ("", "http://192.0.2.5:8010/x-nmos/registration/v1.3")
    assert shown["Format"] == ("", "AES67 · stereo L24 · 48 kHz · 1 ms")
    assert shown["Audio service"] == ("", "Running")
    assert shown["Temperature"] == ("", "48 °C")
    assert shown["Last change"] == ("", "Applied")
    assert 'aria-current="page">Status<' in page
    assert "<h3>More after login</h3>" not in page


@pytest.mark.parametrize("logged_in", [False, True])
def test_the_heading_is_hidden(gateway, logged_in):
    assert '<h2 class="visually-hidden">Status</h2>' in view(gateway, logged_in)


@pytest.mark.parametrize(
    "changes, line",
    [
        ({"gateway": {"unit": "failed"}}, ("fail", "Failed: Failed")),
        ({"board": {"temperature_c": 85}}, ("warn", "Warning: 85 °C")),
    ],
)
def test_format_and_system_opens_on_a_problem_and_names_stays_closed(gateway, changes, line):
    gateway.write_status(**changes)
    page = view(gateway)
    found = disclosures(page)
    assert found["Format and system"][0] is True
    assert found["Names and addresses"][0] is False
    label = "Audio service" if "gateway" in changes else "Temperature"
    assert list_lines(page)[label] == line


def test_a_failed_change_opens_format_and_system(gateway, clock):
    fields = setup_fields(page_password=None, ap_password="", airplay_name="Lounge")
    gateway.post("/save", fields, cookie=gateway.cookie)
    assert list_lines(view(gateway))["Last change"] == ("", "Applied")
    gateway.set_apply_state("activating")
    clock.advance(1)
    assert list_lines(view(gateway))["Last change"] == ("", "Applying")
    gateway.set_apply_state("failed")
    clock.advance(1)
    page = view(gateway)
    assert list_lines(page)["Last change"] == ("fail", "Failed: Failed")
    assert disclosures(page)["Format and system"] == (True, [*FORMAT, "Last change"])
    assert disclosures(page)["Names and addresses"][0] is False


def test_a_null_registry_leaves_names_and_addresses_closed(gateway):
    gateway.write_status(nmos={"registry": None})
    page = view(gateway)
    assert disclosures(page)["Names and addresses"][0] is False
    assert list_lines(page)["NMOS registry"] == ("", "Unknown")


@pytest.mark.parametrize(
    "registry, unit, text",
    [("", "active", "None found"), (None, "activating", "Starting"), (None, "active", "Unknown")],
)
def test_the_registry_line_names_what_it_found(gateway, registry, unit, text):
    gateway.write_status(nmos={"registry": registry}, gateway={"unit": unit})
    assert list_lines(view(gateway))["NMOS registry"] == ("", text)


def test_the_view_refreshes_only_when_asked(gateway):
    refresh = '<meta http-equiv="refresh" content="5">'
    gateway.write_status(age=4)
    page = view(gateway)
    assert refresh not in page
    assert (
        '<p class="hint meta">Updated 4 s ago. <a href="/">Refresh</a>'
        ' <a href="/?live=1">Live</a></p>'
    ) in page
    live = view(gateway, path="/?live=1")
    assert refresh in live
    assert '<p class="hint meta">Updated 4 s ago. <a href="/">Stop</a></p>' in live
    assert ">Refresh<" not in live and ">Live<" not in live
    os.unlink(gateway.status)
    assert "Updated" not in view(gateway)
    assert refresh not in gateway.get("/settings", cookie=gateway.cookie).text
    assert refresh not in gateway.get("/login").text


@pytest.mark.parametrize(
    "changes, logged_in, text",
    [
        ({}, True, "60 % (−12 dB), set on Studio iPad"),
        ({}, False, "60 % (−12 dB), set on the AirPlay sender"),
        ({"airplay": {"client": ""}}, True, "60 % (−12 dB), set on the AirPlay sender"),
        ({"airplay": {"volume_db": -11.53}}, True, "62 % (−12 dB), set on Studio iPad"),
        ({"airplay": {"volume_db": 0}}, True, "100 % (0 dB), set on Studio iPad"),
        ({"airplay": {"volume_db": -144}}, True, "Muted, set on Studio iPad"),
        ({"airplay": {"volume_db": None}}, True, "Set on the AirPlay sender"),
        ({"airplay": {"state": "idle"}}, True, "Set on the AirPlay sender"),
        ({"airplay": {"volume_db": 5}}, True, "Unknown"),
        ({"airplay": {"volume_db": True}}, True, "Unknown"),
    ],
)
def test_the_volume_shows_the_phones_setting(gateway, changes, logged_in, text):
    gateway.write_status(**changes)
    assert list_lines(view(gateway, logged_in))["Volume"] == ("", text)
