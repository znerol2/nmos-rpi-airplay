"""Receiver activations: what the C receiver is told, and what a failed replacement leaves."""

import json
import os

import pytest

from harness import wait_for
from test_smoke import ACTIVATE

FILTERED_SDP = (
    "v=0\r\no=- 1 1 IN IP4 10.0.0.9\r\ns=test\r\nt=0 0\r\nm=audio 5004 RTP/AVP 96\r\n"
    "c=IN IP4 239.1.2.3/32\r\na=source-filter: incl IN IP4 239.1.2.3 10.0.0.9\r\n"
    "a=rtpmap:96 L24/48000/2\r\na=ptime:0.125\r\n"
)

# The fake C receiver fails at the start for group 239.1.2.4, and for group 239.1.2.5 it runs but
# never shows up as the client of the rtp-rx node.
C_RECEIVER = """case "$*" in
  *239.1.2.4*) echo "rtp_rx: bind: Address already in use" >&2; exit 1 ;;
  *239.1.2.5*) exec sleep 60 ;;
esac
echo "t=1 pkts=1000 lost=0 src_drop=5 pt_drop=2 ssrc_change=0 wakes/s=1000"
echo "   pw fill_ms=20.0 corr_ppm=0 under=0 slip=0"
echo "t=2 pkts=8000 lost=0 src_drop=7 pt_drop=2 ssrc_change=1 wakes/s=1000"
echo "   pw fill_ms=20.0 corr_ppm=0 under=0 slip=0"
"""


def rtp_rx_calls(adapter):
    return [c for c in adapter.calls() if c.startswith("rtp_rx ")]


def test_c_receiver_gets_the_source_payload_type_and_quantum(adapter):
    adapter.use_c_receiver(C_RECEIVER)
    body = dict(ACTIVATE, sdp=FILTERED_SDP)
    status, answer = adapter.patch("/api/v1/receiver", body)
    assert status == 200, answer
    assert answer["source_ip"] == "10.0.0.9"
    words = rtp_rx_calls(adapter)[0].split()
    options = dict(zip(words[1::2], words[2::2]))
    assert options["--source"] == "10.0.0.9"
    assert options["--pt"] == "96"
    assert options["--quantum"] == "240"
    assert options["--ptime-us"] == "125"
    receiver = adapter.status()["receiver"]
    assert receiver["payload_type"] == 96
    # The counters come from the last report line of this receiver.
    assert (receiver["packets"], receiver["src_drop"], receiver["ssrc_change"]) == (8000, 7, 1)


@pytest.mark.parametrize(
    "source_ip, sdp",
    [
        ("10.0.0.8", FILTERED_SDP),
        ("", FILTERED_SDP.replace("10.0.0.9\r\n", "10.0.0.9 10.0.0.8\r\n")),
    ],
    ids=["body and filter differ", "filter names two senders"],
)
def test_an_unclear_source_is_refused_before_anything_stops(adapter, source_ip, sdp):
    adapter.use_c_receiver()
    assert adapter.patch("/api/v1/receiver", ACTIVATE)[0] == 200
    status, answer = adapter.patch("/api/v1/receiver", dict(ACTIVATE, sdp=sdp, source_ip=source_ip))
    assert status == 400
    assert "source" in answer["error"]
    assert len(rtp_rx_calls(adapter)) == 1
    assert adapter.status()["receiver"]["active"] is True


def replace_and_fail(adapter, group):
    """Starts a working receiver, then a replacement for group that fails. Returns the answer."""
    adapter.use_c_receiver(C_RECEIVER)
    status, answer = adapter.patch("/api/v1/receiver", ACTIVATE)
    assert status == 200, answer
    first = rtp_rx_calls(adapter)[0]
    status, answer = adapter.patch("/api/v1/receiver", dict(ACTIVATE, multicast_ip=group))
    assert status == 500, answer
    # The previous receiver plays again with its old arguments.
    assert rtp_rx_calls(adapter)[-1] == first
    receiver = adapter.status()["receiver"]
    assert receiver["active"] is True
    assert receiver["multicast_ip"] == "239.1.2.3"
    pid = int(open(adapter.path("rx.pid")).read())
    assert os.path.exists(f"/proc/{pid}")
    return answer


def test_a_replacement_that_fails_at_start_brings_back_the_old_receiver(adapter):
    answer = replace_and_fail(adapter, "239.1.2.4")
    assert "Address already in use" in answer["error"]


def test_a_rtp_rx_node_of_another_process_is_not_taken_as_ready(adapter):
    answer = replace_and_fail(adapter, "239.1.2.5")
    assert "graph" in answer["error"]


# A route script that can't link the second receiver it is asked to link.
ROUTE_FAILS_ONCE = """n=$(cat {stage}/reapplied 2>/dev/null || echo 0)
echo $((n + 1)) >{stage}/reapplied
[ "$n" != 1 ] || {{ echo "missing link rtp-rx:output_FL -> alsa-hw0:playback_FL" >&2; exit 1; }}
"""


def test_a_replacement_that_the_route_cant_link_brings_back_the_old_receiver(adapter):
    with open(adapter.path("aes67-route.sh"), "w") as f:
        f.write(ROUTE_FAILS_ONCE.format(stage=adapter.stage))
    answer = replace_and_fail(adapter, "239.1.2.7")
    assert "did not link the receiver" in answer["error"]


def test_a_failed_replacement_whose_old_receiver_fails_too_leaves_none(adapter):
    adapter.use_c_receiver(C_RECEIVER)
    assert adapter.patch("/api/v1/receiver", ACTIVATE)[0] == 200
    # From now on the graph shows no rtp-rx node at all, so neither receiver becomes ready.
    adapter.script("pw-dump", json.dumps([]))
    status, answer = adapter.patch("/api/v1/receiver", dict(ACTIVATE, multicast_ip="239.1.2.6"))
    assert status == 500
    assert "previous receiver" in answer["error"]
    assert wait_for(lambda: adapter.status()["receiver"]["active"] is False)


def test_an_adapter_without_root_starts_its_receiver(adapter_as_its_user):
    status, answer = adapter_as_its_user.patch("/api/v1/receiver", ACTIVATE)
    assert status == 200, answer
    assert adapter_as_its_user.status()["receiver"]["active"]
