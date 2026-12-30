"""What the running receiver wrote to rx.log: its output and its counters."""

import os
import re

from adapter_state import receiver, stage_path

# A report is a totals line and the playback line that the C receiver prints under it.
REPORT = re.compile(
    r"^t=\S+ pkts=(?P<packets>\d+) lost=(?P<lost>\d+) .*\bsrc_drop=(?P<src_drop>\d+) "
    r"pt_drop=(?P<pt_drop>\d+) ssrc_change=(?P<ssrc_change>\d+)\b.*\n"
    r"   pw .*\bcorr_ppm=(?P<corr_ppm>-?\d+) under=(?P<under>\d+)\b.*\n",
    re.M,
)


def rx_log_path():
    return stage_path("run", "rx.log")


def rx_output(offset):
    """The end of what receivers wrote to rx.log from offset on: at most the last 4 KB."""
    with open(rx_log_path(), "rb") as f:
        end = f.seek(0, os.SEEK_END)
        f.seek(max(offset, end - 4096))
        return f.read().decode(errors="replace")


def rx_counters(running):
    """Totals since the running C receiver started, and its rate correction, from its last
    complete report. The stock engine reports none."""
    if not running or receiver["launch"]["engine"] != "c":
        return dict.fromkeys(REPORT.groupindex)
    reports = list(REPORT.finditer(rx_output(receiver["log_from"])))
    values = reports[-1].groupdict() if reports else dict.fromkeys(REPORT.groupindex, 0)
    return {name: int(value) for name, value in values.items()}
