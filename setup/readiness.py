"""Decides the readiness sentence that answers "is the gateway working?", from the
apply state, the status file and every line's state, also the lines a view doesn't show."""

from collections import namedtuple

import apply_state
import status_rules
from status_file import look, read_status

APPLYING = "The gateway is applying the last change, so the audio stops for a moment."
CHANGE_FAILED = "The last change failed to apply. Check the values and save again."
WORDS = {"fail": "Not ready", "sync": "Starting", "warn": "Check"}

# What a status view reads once per request: the file, why it has none, its age, every line's
# Area, the apply state and the readiness as (state, word, sentence).
Report = namedtuple("Report", "status notice age areas apply ready")


def report(status_path, settings, logged_in):
    status, notice, age = read_status(status_path)
    areas = status_rules.judge(status, settings, logged_in)
    apply = apply_state.state()
    ready = pick(apply, notice, areas, status, logged_in)
    return Report(status, notice, age, areas, apply, ready)


def pick(apply, notice, areas, status, logged_in):
    """The first row that holds. A proven fault comes first, then a start in progress, then a
    proven warning, and last what the page can't prove."""
    if apply == "applying":
        return "sync", "Applying", APPLYING
    if apply == "failed":
        return "fail", "Change failed", CHANGE_FAILED
    if notice:
        return "off", "No status", notice
    shown = [area for area in areas.values() if area]
    for state in ("fail", "sync", "warn"):
        first = next((area for area in shown if area.state == state), None)
        if first:
            return state, WORDS[state], first.reason
    unknown = next((area for area in shown if not area.state), None)
    if unknown:
        return "", "Unknown", unknown.reason
    if areas["sender"].state == "off":
        return "off", "Ready", areas["sender"].reason
    return "ok", "Ready", playing(status, logged_in)


def playing(status, logged_in):
    """The sentence for a working gateway. Before login the sentence names no phone."""
    if look(status, "airplay.state") != "playing":
        return "The AES67 sender is sending."
    client = look(status, "airplay.client") if logged_in else ""
    return f"{client or 'AirPlay'} is playing; the AES67 sender is sending."
