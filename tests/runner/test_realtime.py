"""The send loop and pw-cat, which feeds it, run at SCHED_FIFO 10 at every packet time."""

import pytest


@pytest.mark.parametrize("ptime_us", [1000, 125])
def test_the_sender_and_its_capture_run_at_fifo_10(release, ptime_us):
    release.settings({"aes67_sender_ptime_us": ptime_us})
    release.start()
    status = release.wait()
    assert status is None and release.ready(), (status, release.journal())
    sender = release.calls("aes67-sender")[0].split()
    assert sender[sender.index("--ptime-us") + 1] == str(ptime_us)
    assert sender[sender.index("--fifo") + 1] == "10"
    capture = release.calls("chrt")[0].split()
    assert capture[:4] == ["chrt", "-f", "10", "pw-cat"]
