"""The status view's routing diagram: its paths, its ends and the text that says the same."""

import os
from html import unescape

import pytest

from markup import ends, flow, paths, route_text
from status_helpers import gateway, in_order, view  # noqa: F401

ROUTE_NOT_APPLIED = (
    "The last route change didn't apply. Set the route again in the NMOS controller."
)
RECEIVING = {"active": True, "source_ip": "192.0.2.30", "multicast_ip": "239.2.30.1", "port": 5004}
TO_SENDER = {"h": "M132 35H180", "v": "M30 31H22V161H30"}
AP_OUT = {"h": "M132 37C156 37 156 105 180 105", "v": "M30 33H6V201H30"}
RX_OUT = {"h": "M132 105H180", "v": "M30 75H14V209H30"}


def solid_and_dashed(page, kind):
    solid, dashed = paths(flow(page, kind))
    named = {
        "to sender": TO_SENDER[kind],
        "AirPlay out": AP_OUT[kind],
        "receiver out": RX_OUT[kind],
    }
    return ({name for name, d in named.items() if d in solid},
            {name for name, d in named.items() if d in dashed})  # fmt: skip


ALL_PATHS = {"to sender", "AirPlay out", "receiver out"}


@pytest.mark.parametrize(
    "changes, solid, analog",
    [
        ({}, {"to sender", "AirPlay out"}, ("ok", ["AirPlay"])),
        ({"airplay": {"state": "idle", "client": ""}}, {"to sender", "AirPlay out"},
         ("ok", ["AirPlay"])),
        ({"route": {"applied": "rx"}, "receiver": RECEIVING}, {"to sender", "receiver out"},
         ("ok", ["Network stream"])),
        ({"route": {"applied": "rx"}}, {"to sender", "receiver out"}, ("ok", ["Network stream"])),
        ({"route": {"applied": "none"}, "sender": {"active": False, "enabled": False}}, set(),
         ("off", ["Nothing"])),
        ({"route": {"applied": "mixed"}, "receiver": RECEIVING}, {"to sender"},
         ("fail", ["Route not applied"])),
        ({"route": {"applied": "unknown"}}, {"to sender"}, ("", ["Unknown"])),
        ({"route": {"applied": None}}, {"to sender"}, ("", ["Unknown"])),
        ({"sender": {"active": None}}, {"AirPlay out"}, ("ok", ["AirPlay"])),
    ],
)  # fmt: skip
def test_the_paths_and_ends_follow_the_route_and_the_sender(gateway, changes, solid, analog):
    gateway.write_status(**changes)
    page = view(gateway)
    for kind in ("h", "v"):
        assert solid_and_dashed(page, kind) == (solid, ALL_PATHS - solid)
        assert ends(flow(page, kind))["Analog output"] == analog
    assert (ROUTE_NOT_APPLIED in unescape(page)) == (analog[0] == "fail")


def test_both_drawings_name_the_text_that_follows_them(gateway):
    page = view(gateway)
    for kind, size in (("h", 'width="328" height="156" viewBox="0 0 328 156"'),
                       ("v", 'width="166" height="242" viewBox="0 0 166 242"')):  # fmt: skip
        svg = flow(page, kind)
        assert size in svg
        assert 'role="img" aria-labelledby="route-text"' in svg
        assert 'fill="currentColor" font-size="14"' in svg
    assert in_order(
        page, '<svg class="flow h"', '<svg class="flow v"', '<p class="hint" id="route-text">'
    )


@pytest.mark.parametrize(
    "changes, logged_in, text",
    [
        ({}, True, "AirPlay is routed to the AES67 sender and the analog output. The AES67 receiver is"
         " off."),
        ({"route": {"applied": "rx"}, "receiver": RECEIVING, "sender": {"active": False}}, True,
         "AirPlay isn't routed to the AES67 sender. The AES67 receiver is routed to the analog"
         " output. The AES67 receiver is on, from 192.0.2.30 (239.2.30.1:5004)."),
        ({"route": {"applied": "rx"}, "receiver": {**RECEIVING, "source_ip": ""}}, True,
         "AirPlay is routed to the AES67 sender. The AES67 receiver is routed to the analog"
         " output. The AES67 receiver is on, from any sender (239.2.30.1:5004)."),
        ({"route": {"applied": "rx"}, "receiver": RECEIVING}, False,
         "AirPlay is routed to the AES67 sender. The AES67 receiver is routed to the analog"
         " output. The AES67 receiver is on."),
        ({"route": {"applied": "none"}}, True, "AirPlay is routed to the AES67 sender. Nothing is"
         " routed to the analog output. The AES67 receiver is off."),
        ({"route": {"applied": "mixed"}}, True, "AirPlay is routed to the AES67 sender. The analog"
         " output route didn't apply. The AES67 receiver is off."),
        ({"route": {"applied": "unknown"}}, True, "AirPlay is routed to the AES67 sender. The"
         " analog output route is unknown. The AES67 receiver is off."),
        ({"sender": {"active": "yes"}, "receiver": {"active": None}}, True,
         "The route from AirPlay to the AES67 sender is unknown. AirPlay is routed to the analog"
         " output. The AES67 receiver's state is unknown."),
    ],
)  # fmt: skip
def test_the_text_equivalent_says_what_is_routed(gateway, changes, logged_in, text):
    gateway.write_status(**changes)
    page = view(gateway, logged_in)
    assert route_text(page) == text
    assert "plays" not in route_text(page)


def test_without_a_status_every_path_is_dashed_and_no_end_has_a_state(gateway):
    os.unlink(gateway.status)
    page = view(gateway)
    for kind in ("h", "v"):
        assert solid_and_dashed(page, kind) == (set(), ALL_PATHS)
        assert {end.state for end in ends(flow(page, kind)).values()} == {""}
    assert route_text(page) == (
        "The routes are unknown, because the gateway's status is missing or out of date."
    )


def test_the_ends_show_their_states_and_details(gateway):
    gateway.write_status(route={"applied": "rx"}, receiver=RECEIVING)
    public = ends(flow(view(gateway, logged_in=False), "h"))
    assert public == {
        "AirPlay": ("ok", ["Playing"]),
        "AES67 receiver": ("ok", ["On"]),
        "AES67 sender": ("ok", ["Sending"]),
        "Analog output": ("ok", ["Network stream"]),
    }
    shown = ends(flow(view(gateway), "v"))
    assert shown["AirPlay"] == ("ok", ["Studio iPad"])
    assert shown["AES67 receiver"] == ("ok", ["from 192.0.2.30", "239.2.30.1:5004"])
    assert shown["AES67 sender"] == ("ok", ["239.2.10.1:5004"])
    gateway.write_status(gateway={"unit": "inactive"}, receiver={"active": False})
    stopped = ends(flow(view(gateway), "h"))
    assert stopped["AirPlay"] == ("fail", ["Audio service st…"])
    assert stopped["AES67 receiver"] == ("off", ["Off"])


def test_before_login_the_diagram_holds_no_address_and_no_client(gateway):
    gateway.write_status(route={"applied": "rx"}, receiver=RECEIVING)
    page = view(gateway, logged_in=False)
    playback = page[page.index("<h3>Playback</h3>") : page.index("<h3>More after login</h3>")]
    for hidden in ("Studio iPad", "192.0.2", "239.2"):
        assert hidden not in playback


def test_after_login_the_diagram_holds_the_client_escaped_and_cut(gateway):
    gateway.write_status(airplay={"client": '<b>&" A long phone name'})
    page = view(gateway)
    for kind in ("h", "v"):
        assert ends(flow(page, kind))["AirPlay"] == ("ok", ['<b>&" A long pho…'])
    assert "&lt;b&gt;&amp;&quot; A long pho…" in flow(page, "h")
    assert "<b>&" not in page
    assert route_text(page).startswith("AirPlay is routed")
