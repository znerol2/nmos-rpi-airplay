"""The counters in /status that come from the sender's status reply and the receiver's reports."""

from harness import FakeSender, wait_for
from test_smoke import ACTIVATE

# Two reports, each a totals line and the playback line under it, as the C receiver prints them,
# then a totals line whose playback line isn't written yet.
REPORTS = """
echo "t=1 pkts=1000 lost=0 reorder=0 late=0 dup=0 bad=0 src_drop=0 pt_drop=0 ssrc_change=0"
echo "   pw fill_ms=20.0 fill_min_ms=19.5 fill_max_ms=20.5 corr_ppm=3 under=0 slip=0"
echo "t=2 pkts=2000 lost=4 reorder=0 late=0 dup=0 bad=0 src_drop=0 pt_drop=0 ssrc_change=0"
echo "   pw fill_ms=20.0 fill_min_ms=19.5 fill_max_ms=20.5 corr_ppm=-12 under=2 slip=0"
echo "t=3 pkts=3000 lost=9 reorder=0 late=0 dup=0 bad=0 src_drop=0 pt_drop=0 ssrc_change=0"
"""


def receiver_counters(adapter):
    receiver = adapter.status()["receiver"]
    return {k: receiver[k] for k in ("packets", "lost", "under", "corr_ppm")}


def test_sender_rate_correction_comes_from_its_status_reply(adapter):
    assert adapter.status()["sender"]["ratio_ppm"] is None
    sender = FakeSender(adapter.path("run", "sender.ctl"))
    sender.state["ratio_ppm"] = -8.5
    assert adapter.status()["sender"]["ratio_ppm"] == -8.5


def test_c_receiver_counters_come_from_its_last_complete_report(adapter):
    adapter.use_c_receiver(REPORTS)
    assert adapter.patch("/api/v1/receiver", ACTIVATE)[0] == 200
    expected = {"packets": 2000, "lost": 4, "under": 2, "corr_ppm": -12}
    assert wait_for(lambda: receiver_counters(adapter) == expected), receiver_counters(adapter)


def test_c_receiver_counters_are_zero_before_its_first_report(adapter):
    adapter.use_c_receiver()
    assert adapter.patch("/api/v1/receiver", ACTIVATE)[0] == 200
    assert receiver_counters(adapter) == {"packets": 0, "lost": 0, "under": 0, "corr_ppm": 0}


def test_stock_receiver_has_no_counters(adapter):
    assert adapter.patch("/api/v1/receiver", ACTIVATE)[0] == 200
    assert set(receiver_counters(adapter).values()) == {None}
