"""Receiver activations that the adapter refuses before anything stops."""

import pytest

from test_receiver import FILTERED_SDP
from test_smoke import ACTIVATE, SDP


@pytest.mark.parametrize("ptime", ["1.2.3", "abc"])
def test_a_malformed_packet_time_is_refused_with_an_answer(adapter, ptime):
    sdp = SDP.replace("a=ptime:1\r\n", f"a=ptime:{ptime}\r\n")
    status, answer = adapter.patch("/api/v1/receiver", dict(ACTIVATE, sdp=sdp))
    assert status == 400
    assert "packet time" in answer["error"]


def test_the_stock_receiver_refuses_a_source_it_cant_filter(adapter):
    status, answer = adapter.patch("/api/v1/receiver", dict(ACTIVATE, sdp=FILTERED_SDP))
    assert status == 400
    assert "source" in answer["error"] and "stock" in answer["error"]
    assert adapter.status()["receiver"]["active"] is False


def test_the_stock_receiver_still_plays_any_sender(adapter):
    assert adapter.patch("/api/v1/receiver", ACTIVATE)[0] == 200


@pytest.mark.parametrize(
    "line",
    [
        "a=source-filter: excl IN IP4 239.1.2.3 10.0.0.9",
        "a=source-filter: incl IN IP4 239.1.2.3",
        "a=source-filter: nonsense",
    ],
    ids=["excl", "no sender", "malformed"],
)
def test_the_stock_receiver_refuses_any_source_filter_line(adapter, line):
    sdp = FILTERED_SDP.replace("a=source-filter: incl IN IP4 239.1.2.3 10.0.0.9", line)
    status, answer = adapter.patch("/api/v1/receiver", dict(ACTIVATE, sdp=sdp))
    assert status == 400
    assert "source" in answer["error"] and "stock" in answer["error"]
    assert adapter.status()["receiver"]["active"] is False


def test_the_c_receiver_refuses_an_excl_source_filter(adapter):
    adapter.use_c_receiver()
    sdp = FILTERED_SDP.replace("incl IN IP4 239.1.2.3 10.0.0.9", "excl IN IP4 239.1.2.3 10.0.0.9")
    status, answer = adapter.patch("/api/v1/receiver", dict(ACTIVATE, sdp=sdp))
    assert status == 400
    assert "incl" in answer["error"]
    assert adapter.status()["receiver"]["active"] is False
