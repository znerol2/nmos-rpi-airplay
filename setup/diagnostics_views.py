"""Builds the diagnostics view: the numbers to check when audio misbehaves, in tables."""

import math
from collections import namedtuple

import readiness
from areas import Area
from board_rules import receiver_source, route
from graph import offset_graph
from page import render
from status_file import FLAG, NUMBER, look, need
from status_parts import opening, read, table_row

# A table row: its label, the function that reads its Area, and its hint for jargon.
Row = namedtuple("Row", "label line hint", defaults=("",))


def span(ns):
    """A time in the unit that reads best."""
    size = abs(ns)
    if size < 1000:
        return f"{size:.0f} ns"
    if size < 1_000_000:
        return f"{size / 1000:.1f} µs"
    return f"{size / 1_000_000:.2f} ms"


# The rows' values. Each takes the status and returns an Area, or raises Unknown.
def offset(status):
    ns = need(status, "ptp.offset_ns", NUMBER)
    sign = "+" if ns > 0 else "−" if ns < 0 else ""
    return Area("", sign + span(ns))


def mean_path_delay(status):
    return Area("", span(need(status, "ptp.mean_path_delay_ns", NUMBER)))


def port_state(status):
    state = need(status, "ptp.port_state")
    return Area("warn" if state != "SLAVE" else "", state)


def grandmaster(status):
    return Area("", need(status, "ptp.gmid") or "None yet")


def count(path, unit=""):
    return lambda status: Area("", f"{need(status, path, NUMBER):.0f}{unit}")


def clock_mode(status):
    return Area("", need(status, "sender.clock_mode", allowed=("strict", "fallback")).capitalize())


def correction(path, decimals, warn_at=math.inf):
    def line(status):
        ppm = need(status, path, NUMBER)
        text = f"{ppm:+.{decimals}f} ppm".replace("-", "−")
        return Area("warn" if abs(ppm) >= warn_at else "", text)

    return line


def receiver(status):
    if not need(status, "receiver.active", FLAG):
        return Area("", "Off")
    source, group = receiver_source(status)
    return Area("", f"On, {source} ({group})")


PTP_ROWS = [
    Row("Offset", offset),
    Row("Mean path delay", mean_path_delay, "Time a PTP message takes across the network."),
    Row("Port state", port_state),
    Row("Grandmaster", grandmaster),
    Row("PTP domain", count("ptp.domain")),
    Row("Timestamping", lambda status: Area("", "Software")),
    Row("Clock mode", clock_mode),
]
SENDER_ROWS = [
    Row("Packets sent", count("sender.packets_per_s", " packets/s")),
    Row("Send errors", count("sender.send_errors")),
    Row("Input underflows", count("sender.underflow"),
        "Times the sender had no audio ready to send."),
    Row("Rate correction", correction("sender.ratio_ppm", 1, warn_at=3000),
        "How far the sender adjusts to the PTP clock."),
]  # fmt: skip
RECEIVER_ROWS = [
    Row("AES67 receiver", receiver),
    Row("Packets received", count("receiver.packets_per_s", " packets/s")),
    Row("Lost packets", count("receiver.lost")),
    Row("Underruns", count("receiver.under"), "Times the output ran out of received audio."),
    Row("Rate correction", correction("receiver.corr_ppm", 0),
        "How far the receiver adjusts to the sender."),
]  # fmt: skip
OUTPUT_ROWS = [Row("Analog output route", route)]


def table(status, rows):
    html = ""
    for row in rows:
        area = read(row.line, status)
        # The grandmaster's ID is monospace; "None yet" and Unknown aren't IDs.
        code = row.line is grandmaster and area.value not in ("None yet", "Unknown")
        html += table_row(row.label, area, row.hint, code)
    return f"<table>{html}</table>"


def diagnostics_page(status_path, settings, live=False):
    report = readiness.report(status_path, settings, True)
    status = report.status
    # A receiver that is off has no counters to show.
    receiver_rows = RECEIVER_ROWS[:1] if look(status, "receiver.active") is False else RECEIVER_ROWS
    body = opening(report, "/diagnostics", live)
    body += "<h3>PTP</h3>" + offset_graph(look(status, "ptp.offset_history_ns"))
    body += table(status, PTP_ROWS)
    body += "<h3>Sender</h3>" + table(status, SENDER_ROWS)
    body += "<h3>Receiver</h3>" + table(status, receiver_rows)
    body += "<h3>Output</h3>" + table(status, OUTPUT_ROWS)
    return render("Diagnostics", body, "/diagnostics", refresh=live, hide_heading=True)
