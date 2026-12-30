"""Builds the status view, public or after login, from the status file that the status
writer keeps. Every value from the file or the settings goes through html.escape."""

import socket

import apply_state
import readiness
from page import paragraph, render
from route_diagram import routing
from status_file import NUMBER, Unknown, look, need
from status_parts import area_line, detail_list, disclosure, opening, read
from areas import UNITS, Area

LOGIN_PROMPT = "Log in to see addresses, diagnostics and settings."
SET_ON_SENDER = "Set on the AirPlay sender"
# The area lines each view shows, by the key status_rules gives them.
PUBLIC_AREAS = [("clock", "PTP clock"), ("airplay", "AirPlay"), ("sender", "AES67 sender")]
ALL_AREAS = [*PUBLIC_AREAS, ("nmos", "NMOS"), ("network", "Network"), ("board", "Board")]


# The detail lines. Each takes the status, the settings and whether the view is after login, and
# returns an Area, or raises Unknown.
def volume(status, settings, logged_in):
    """The volume the phone set, as a share of the AirPlay range and in dB."""
    if need(status, "airplay.state", allowed=("playing", "idle")) != "playing":
        return Area("", SET_ON_SENDER)
    if look(status, "airplay.volume_db") is None:
        return Area("", SET_ON_SENDER)
    db = need(status, "airplay.volume_db", NUMBER)
    client = need(status, "airplay.client") if logged_in else ""
    where = f"set on {client or 'the AirPlay sender'}"
    if db == -144:
        return Area("", f"Muted, {where}")
    if not -30 <= db <= 0:
        raise Unknown("airplay.volume_db")
    whole = round(db)
    decibels = f"−{-whole} dB" if whole < 0 else "0 dB"
    return Area("", f"{round((db + 30) / 30 * 100)} % ({decibels}), {where}")


def stored(key):
    """A line that shows a setting, or the gateway's name when it isn't set."""
    return lambda status, settings, logged_in: Area("", settings.get(key) or socket.gethostname())


def packet_format(status, settings, logged_in):
    ptime_us = need(status, "sender.ptime_us", NUMBER)
    time_text = f"{ptime_us / 1000:g} ms" if ptime_us >= 1000 else f"{ptime_us:g} µs"
    return Area("", f"AES67 · stereo L24 · 48 kHz · {time_text}")


def registry(status, settings, logged_in):
    if look(status, "nmos.registry") is None and look(status, "gateway.unit") == "activating":
        return Area("", "Starting")
    return Area("", need(status, "nmos.registry") or "None found")


def audio_service(status, settings, logged_in):
    names = {"active": "Running", "activating": "Starting", "deactivating": "Stopping",
             "inactive": "Stopped", "failed": "Failed"}  # fmt: skip
    state = need(status, "gateway.unit", allowed=UNITS)
    return Area("fail" if state == "failed" else "", names[state])


def media_address(status, settings, logged_in):
    mode = "DHCP" if settings["address"] == "dhcp" else "fixed"
    return Area("", f"{need(status, 'sender.src_ip')} ({mode})")


def sends_to(status, settings, logged_in):
    return Area("", f"{need(status, 'sender.dst_ip')}:{need(status, 'sender.dst_port', NUMBER):g}")


def temperature(status, settings, logged_in):
    degrees = need(status, "board.temperature_c", NUMBER)
    return Area("warn" if degrees >= 80 else "", f"{degrees:.0f} °C")


def last_change(apply):
    """The apply unit's state, once the page has started a run since its own start."""
    names = {"applying": "Applying", "failed": "Failed", "idle": "Applied"}
    return Area("fail" if apply == "failed" else "", names[apply])


PUBLIC_PLAYBACK = [("Volume", volume), ("AirPlay name", stored("airplay_name")),
                   ("Network name (Wi-Fi)", stored("ssid"))]  # fmt: skip
NAMES_AND_ADDRESSES = [
    ("Network name (Wi-Fi)", stored("ssid")),
    ("AirPlay name", stored("airplay_name")),
    ("NMOS label", stored("nmos_label")),
    ("Media IP address", media_address),
    ("Sends to", sends_to),
    ("NMOS registry", registry),
]
FORMAT_AND_SYSTEM = [
    ("Format", packet_format),
    ("Audio service", audio_service),
    ("Temperature", temperature),
]


def lines(rows, status, settings, logged_in):
    return [(label, read(line, status, settings, logged_in)) for label, line in rows]


def area_lines(report, shown):
    """The area lines in their fixed order. The board line shows only while it warns."""
    html = "".join(area_line(name, report.areas[key]) for key, name in shown if report.areas[key])
    return f'<dl class="areas">{html}</dl>'


def playback(report, settings, logged_in):
    rows = PUBLIC_PLAYBACK if not logged_in else PUBLIC_PLAYBACK[:1]
    drawing = routing(report.status, report.areas, logged_in, not report.notice)
    return (
        "<h3>Playback</h3>" + drawing + detail_list(lines(rows, report.status, settings, logged_in))
    )


def more(report, settings):
    """The two disclosures that only a logged-in view shows."""
    status = report.status
    system = lines(FORMAT_AND_SYSTEM, status, settings, True)
    if apply_state.last_start is not None:
        system.append(("Last change", last_change(report.apply)))
    names = lines(NAMES_AND_ADDRESSES, status, settings, True)
    return disclosure("Names and addresses", names) + disclosure("Format and system", system)


def login_prompt():
    return (
        "<h3>More after login</h3>"
        + paragraph(LOGIN_PROMPT)
        + '<a class="primary" href="/login">Log in</a>'
    )


def status_page(status_path, settings, logged_in, live=False):
    """The status view. After login it has the top bar, every area and the two disclosures."""
    report = readiness.report(status_path, settings, logged_in)
    body = opening(report, "/", live)
    body += area_lines(report, ALL_AREAS if logged_in else PUBLIC_AREAS)
    body += playback(report, settings, logged_in)
    body += more(report, settings) if logged_in else login_prompt()
    current = "/" if logged_in else None
    return render("Status", body, current, refresh=live, hide_heading=True)
