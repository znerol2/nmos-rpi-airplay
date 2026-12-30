"""nmos/adapter.py against shims for pmc and the PipeWire tools."""

import os
import re

from harness import wait_for

SDP = (
    "v=0\r\no=- 1 1 IN IP4 10.0.0.9\r\ns=test\r\nt=0 0\r\nm=audio 5004 RTP/AVP 97\r\n"
    "c=IN IP4 239.1.2.3/32\r\na=rtpmap:97 L24/48000/2\r\na=ptime:1\r\n"
)
ACTIVATE = {
    "active": True,
    "sdp": SDP,
    "port": 5004,
    "interface_ip": "10.0.0.5",
    "multicast_ip": "239.1.2.3",
}


def test_status_shows_the_last_poll_and_no_clock_before_it_settles(adapter):
    detail = wait_for(lambda: adapter.status()["ptp_detail"]["port_state"] == "SLAVE")
    assert detail, adapter.status()
    status = adapter.status()
    assert status["ptp_detail"]["offset_ns"] == 120
    assert status["ptp"]["state"] == "invalid"
    assert status["ptp"]["gmid"] == ""
    assert status["ptp"]["generation"] == 0
    assert any(c.startswith("pmc ") and "GET GRANDMASTER_SETTINGS_NP" in c for c in adapter.calls())


def test_status_carries_the_sender_sdp(adapter):
    sdp = adapter.status()["sender"]["sdp"]
    # The sender doesn't answer here, so the SDP names the media interface address.
    assert re.search(r"^o=- \d+ \d+ IN IP4 10\.0\.0\.5\r$", sdp, re.M)
    assert "a=ptime:1\r\n" in sdp
    # No clock was ever valid and there is no --src-mac, so no reference clock is named.
    assert "ts-refclk" not in sdp
    assert adapter.request("GET", "/api/v1/sender/sdp")[0] == 404


def test_receiver_activation_starts_and_stops_the_stock_receiver(adapter):
    status, answer = adapter.patch("/api/v1/receiver", ACTIVATE)
    assert status == 200, answer
    pid = int(open(adapter.path("rx.pid")).read())
    assert any(c.startswith("pipewire -c ") and c.endswith("rx.conf") for c in adapter.calls())
    conf = open(adapter.path("run", "rx.conf")).read()
    assert "source.ip = 239.1.2.3" in conf and "source.port = 5004" in conf
    # The new node has no links yet, so the adapter applies the route again.
    assert "route reapply" in adapter.calls()
    receiver = adapter.status()["receiver"]
    assert receiver["active"] is True
    assert receiver["payload_type"] == 97
    # The stock engine reports no counters.
    assert receiver["packets"] is None

    status, _ = adapter.patch("/api/v1/receiver", {"active": False})
    assert status == 200
    assert wait_for(lambda: not os.path.exists(f"/proc/{pid}"))
    assert adapter.status()["receiver"]["active"] is False


def test_a_failed_route_script_reports_its_exit_status(adapter):
    with open(adapter.path("aes67-route.sh"), "w") as f:
        f.write("exit 7\n")
    status, answer = adapter.patch("/api/v1/route", {"route": "rx"})
    assert status == 500
    assert "exit 7" in answer["error"]
