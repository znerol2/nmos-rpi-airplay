"""The C receiver and the SDP's source filter: the forms it takes and the ones it refuses."""

import pytest

from test_receiver import FILTERED_SDP, rtp_rx_calls
from test_smoke import ACTIVATE

LINE = "a=source-filter: incl IN IP4 239.1.2.3 10.0.0.9"


def activate(adapter, *lines):
    adapter.use_c_receiver()
    sdp = FILTERED_SDP.replace(LINE, "\r\n".join(lines))
    return adapter.patch("/api/v1/receiver", dict(ACTIVATE, sdp=sdp))


@pytest.mark.parametrize(
    "line",
    [
        "a=source-filter:incl IN IP4 239.1.2.3 10.0.0.9",
        "a=source-filter: incl IN IP4 * 10.0.0.9",
        "a=source-filter:  incl  IN  IP4  239.1.2.3  10.0.0.9 ",
    ],
    ids=["no space after the colon", "any destination", "extra spaces"],
)
def test_a_filter_for_one_sender_names_the_source(adapter, line):
    status, answer = activate(adapter, line)
    assert status == 200, answer
    assert answer["source_ip"] == "10.0.0.9"
    assert "--source 10.0.0.9" in rtp_rx_calls(adapter)[0]


@pytest.mark.parametrize(
    "lines, reason",
    [
        (["a=source-filter: incl IN IP4 239.1.2.3"], "names no sender"),
        (["a=source-filter: incl IN IP4 239.1.2.3   "], "names no sender"),
        (["a=source-filter:"], "'incl IN IP4'"),
        (["a=source-filter: nonsense"], "'incl IN IP4'"),
        (["a=source-filter: incl IN IP6 239.1.2.3 10.0.0.9"], "'incl IN IP4'"),
        (["a=source-filter: incl IN IP4 banana 10.0.0.9"], "is for 'banana'"),
        (["a=source-filter: incl IN IP4 239.9.9.9 10.0.0.9"], "is for '239.9.9.9'"),
        (["a=source-filter: incl IN IP4 239.1.2.3 10.0.0.9 10.0.0.8"], "more than one sender"),
        ([LINE, LINE.replace("10.0.0.9", "10.0.0.8")], "more than one sender"),
        (["a=source-filter: incl IN IP4 239.1.2.3 10.0.0"], "not a unicast IPv4 address"),
        (["a=source-filter: incl IN IP4 239.1.2.3 239.1.2.9"], "not a unicast IPv4 address"),
    ],
    ids=[
        "no sender",
        "whitespace sender",
        "empty",
        "malformed",
        "IPv6",
        "nonsense destination",
        "other group",
        "two senders",
        "two lines",
        "short address",
        "multicast sender",
    ],
)
def test_a_filter_the_receiver_cant_keep_is_refused(adapter, lines, reason):
    status, answer = activate(adapter, *lines)
    assert status == 400, answer
    assert "source filter" in answer["error"] and reason in answer["error"], answer["error"]
    assert rtp_rx_calls(adapter) == []


def test_a_filter_for_the_sdp_group_is_refused_when_the_receiver_joins_another(adapter):
    adapter.use_c_receiver()
    body = dict(ACTIVATE, sdp=FILTERED_SDP, multicast_ip="239.1.2.8")
    status, answer = adapter.patch("/api/v1/receiver", body)
    assert status == 400, answer
    assert "is for '239.1.2.3', not the group 239.1.2.8" in answer["error"]
