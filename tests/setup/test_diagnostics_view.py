"""The diagnostics view: its login, its readiness sentence and refresh, its tables and hints, and
its graph in the page."""

import re
from html import unescape

import pytest

from markup import ready, table_rows

RECEIVING = {
    "active": True,
    "source_ip": "192.0.2.30",
    "multicast_ip": "239.2.30.1",
    "port": 5004,
    "packets_per_s": 1000.0,
    "lost": 0,
    "under": 3,
    "corr_ppm": -12.0,
}
HINTS = {
    "Mean path delay": "Time a PTP message takes across the network.",
    "Input underflows": "Times the sender had no audio ready to send.",
    "Underruns": "Times the output ran out of received audio.",
}
ROUTE_NOT_APPLIED = (
    "The last route change didn't apply. Set the route again in the NMOS controller."
)


@pytest.fixture
def gateway(gateway):
    gateway.set_up()
    gateway.cookie = gateway.log_in()
    gateway.write_status()
    return gateway


def view(gateway, path="/diagnostics"):
    return gateway.get(path, cookie=gateway.cookie).text


def values(page):
    return {label: row.value for label, row in table_rows(page).items()}


def test_before_setup_the_view_goes_to_the_start(start_gateway):
    response = start_gateway().get("/diagnostics")
    assert (response.status, response.headers["Location"]) == (303, "/")


def test_logged_out_the_view_asks_for_a_login_that_returns_to_it(start_gateway):
    gateway = start_gateway()
    gateway.set_up()
    page = gateway.get("/diagnostics").text
    assert 'name="next" value="/diagnostics"' in page
    assert "Offset" not in page


def test_the_view_opens_with_the_readiness_sentence_and_an_opt_in_refresh(gateway):
    gateway.write_status(age=2)
    page = view(gateway)
    assert '<h2 class="visually-hidden">Diagnostics</h2>' in page
    assert ready(page) == ("Ready", "ok", "Studio iPad is playing; the AES67 sender is sending.")
    assert page.index('<p class="ready') < page.index('class="hint meta"') < page.index("<h3>")
    assert (
        '<p class="hint meta">Updated 2 s ago. <a href="/diagnostics">Refresh</a>'
        ' <a href="/diagnostics?live=1">Live</a></p>'
    ) in page
    assert '<meta http-equiv="refresh"' not in page
    live = view(gateway, "/diagnostics?live=1")
    assert '<meta http-equiv="refresh" content="5">' in live
    assert '<p class="hint meta">Updated 2 s ago. <a href="/diagnostics">Stop</a></p>' in live


def test_the_view_shows_the_numbers_in_tables_and_the_graph(gateway):
    page = view(gateway)
    assert values(page) == {
        "Offset": "+820 ns",
        "Mean path delay": "34.2 µs",
        "Port state": "SLAVE",
        "Grandmaster": "02-00-00-FF-FE-00-00-01",
        "PTP domain": "127",
        "Timestamping": "Software",
        "Clock mode": "Strict",
        "Packets sent": "1000 packets/s",
        "Send errors": "0",
        "Input underflows": "0",
        "Rate correction": "+12.4 ppm",
        "AES67 receiver": "Off",
        "Analog output route": "AirPlay",
    }
    assert re.findall(r"<h3>(.*?)</h3>", page) == ["PTP", "Sender", "Receiver", "Output"]
    sections = re.findall(r"<h3>[^<]*</h3>(.*?)(?=<h3>|</main>)", page)
    assert all(re.fullmatch(r"(?:<svg.*</svg><p[^>]*>[^<]*</p>)?<table>.*</table>", section)
               for section in sections)  # fmt: skip
    assert "<dl" not in page
    assert "<svg" in page
    assert 'aria-current="page">Diagnostics<' in page


def test_jargon_rows_carry_their_hints(gateway):
    gateway.write_status(receiver=RECEIVING)
    rows = table_rows(view(gateway))
    for label, hint in HINTS.items():
        assert rows[label].hint == hint
    # Both tables have a rate correction; the receiver's comes last.
    assert rows["Rate correction"].hint == "How far the receiver adjusts to the sender."
    gateway.write_status()
    assert table_rows(view(gateway))["Rate correction"].hint == (
        "How far the sender adjusts to the PTP clock."
    )
    assert rows["Offset"].hint == ""


def test_a_route_not_applied_is_a_failed_row_with_its_action(gateway):
    gateway.write_status(route={"applied": "mixed"})
    page = view(gateway)
    row = table_rows(page)["Analog output route"]
    assert row == ("fail", ROUTE_NOT_APPLIED, "Failed: Route not applied")
    assert re.search(r'<tr class="fail"><th scope="row">Analog output route<p class="hint">.*?'
                     r'</th><td><span class="mark" aria-hidden="true"></span>', page)  # fmt: skip
    assert "<b>Route not applied</b>" in page


@pytest.mark.parametrize(
    "change, label, state",
    [
        ({"ptp": {"port_state": "LISTENING"}}, "Port state", "warn"),
        ({"sender": {"ratio_ppm": 3000.0}}, "Rate correction", "warn"),
        ({"sender": {"ratio_ppm": -3000.0}}, "Rate correction", "warn"),
    ],
)
def test_a_warning_row_has_the_class_on_the_row_and_the_mark_in_the_cell(gateway, change, label,
                                                                          state):  # fmt: skip
    gateway.write_status(**change)
    page = view(gateway)
    assert table_rows(page)[label].state == state
    assert re.search(rf'<tr class="{state}"><th scope="row">{label}(?:<p class="hint">[^<]*</p>)?'
                     r'</th><td><span class="mark"', page)  # fmt: skip


def test_a_receiver_that_is_on_shows_its_counters(gateway):
    gateway.write_status(receiver=RECEIVING)
    shown = values(view(gateway))
    assert shown["AES67 receiver"] == "On, from 192.0.2.30 (239.2.30.1:5004)"
    assert shown["Packets received"] == "1000 packets/s"
    assert shown["Lost packets"] == "0"
    assert shown["Underruns"] == "3"
    assert shown["Rate correction"] == "−12 ppm"


def test_a_receiver_that_is_off_hides_its_counters(gateway):
    shown = values(view(gateway))
    for label in ("Packets received", "Lost packets", "Underruns"):
        assert label not in shown


def test_a_receiver_with_no_set_sender_takes_any_sender(gateway):
    gateway.write_status(receiver={**RECEIVING, "source_ip": ""})
    assert values(view(gateway))["AES67 receiver"] == "On, from any sender (239.2.30.1:5004)"


def test_the_stock_receiver_engine_has_no_counters(gateway):
    gateway.write_status(receiver={**RECEIVING, "lost": None, "under": None, "corr_ppm": None})
    shown = values(view(gateway))
    assert (shown["Lost packets"], shown["Underruns"]) == ("Unknown", "Unknown")


@pytest.mark.parametrize(
    "change, label, text",
    [
        ({"ptp": {"offset_ns": -820}}, "Offset", "−820 ns"),
        ({"ptp": {"offset_ns": 0}}, "Offset", "0 ns"),
        ({"ptp": {"offset_ns": 1_230_000}}, "Offset", "+1.23 ms"),
        ({"sender": {"ratio_ppm": -12.4}}, "Rate correction", "−12.4 ppm"),
        ({"ptp": {"gmid": ""}}, "Grandmaster", "None yet"),
        ({"route": {"applied": "rx"}}, "Analog output route", "Network stream"),
        ({"route": {"applied": "none"}}, "Analog output route", "Nothing"),
        ({"route": {"applied": "unknown"}}, "Analog output route", "Unknown"),
    ],
)
def test_values_show_in_their_formats(gateway, change, label, text):
    gateway.write_status(**change)
    assert values(view(gateway))[label] == text


def test_the_grandmaster_is_monospace(gateway):
    assert "<td><code>02-00-00-FF-FE-00-00-01</code></td>" in view(gateway)


def test_without_a_status_every_value_is_unknown_and_the_graph_has_a_note(gateway):
    gateway.write_status(age=60)
    page = view(gateway)
    shown = values(page)
    assert shown["Offset"] == shown["Packets sent"] == shown["AES67 receiver"] == "Unknown"
    assert shown["Timestamping"] == "Software"
    assert "No offset data yet." in page
    assert "<svg" not in page
    assert ready(page)[0] == "No status"
    assert "out of date" in unescape(page)
