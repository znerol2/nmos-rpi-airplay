"""Judges the AirPlay, AES67 sender and NMOS lines."""

import socket

from areas import NO_AUDIO, RESTARTS_ITSELF, STOPPED, UNITS, Area, unit
from clock_rules import CLOCKS, INTERNAL_CLOCK, NOT_LOCKED, PTP_STATES
from status_file import FLAG, need

CLOCK_MODES = ("strict", "fallback")


def airplay(status, settings, logged_in):
    """The AirPlay line. After login, a playing line names the phone."""
    gateway = unit(status)
    if gateway in STOPPED:
        reason = f"The audio service has stopped, {NO_AUDIO}"
        return Area("fail", "Audio service stopped", RESTARTS_ITSELF, reason)
    if gateway == "activating":
        reason = (
            "The gateway is starting. This usually takes under a minute after a start or a save."
        )
        return Area("sync", "Starting", "", reason)
    if need(status, "airplay.unit", allowed=UNITS) != "active":
        name = settings.get("airplay_name") or socket.gethostname()
        reason = f"AirPlay has stopped, so phones can't play to {name}."
        return Area("fail", "AirPlay stopped", RESTARTS_ITSELF, reason)
    if need(status, "airplay.state", allowed=("playing", "idle")) == "idle":
        return Area("ok", "Ready")
    client = need(status, "airplay.client") if logged_in else ""
    return Area("ok", f"Playing from {client}" if client else "Playing")


def sender(status, settings, logged_in):
    """The AES67 sender line."""
    if unit(status) == "activating":
        return Area(
            "sync", "Waits for the PTP clock", "", "The AES67 sender waits for the PTP clock."
        )
    if need(status, "sender.active", FLAG):
        if need(status, "sender.clock", allowed=CLOCKS) == "internal":
            action = "Receivers can drift until the PTP clock locks again."
            return Area("warn", "Sending on internal clock", action, INTERNAL_CLOCK)
        return Area("ok", "Sending")
    if not need(status, "sender.enabled", FLAG):
        return Area("off", "Off", "", "The AES67 sender is off in the NMOS controller.")
    strict = need(status, "sender.clock_mode", allowed=CLOCK_MODES) == "strict"
    if strict and need(status, "ptp.state", allowed=PTP_STATES) == "invalid":
        # The clock line carries the action.
        return Area("fail", "Stopped: waits for the PTP clock", "", NOT_LOCKED)
    action = (
        "The NMOS controller turned the sender on, but it doesn't send. If this lasts more than a"
        " minute, unplug the gateway and plug it back in."
    )
    reason = f"The AES67 sender is on but doesn't send, {NO_AUDIO}"
    return Area("fail", "On, not sending", action, reason)


def nmos(status, settings, logged_in):
    """The NMOS line. Without a registry setting, the node looks for one with DNS-SD."""
    if unit(status) == "activating":
        return Area("sync", "Starting", "", "The NMOS node is starting.")
    if need(status, "nmos.registry"):
        return Area("ok", "Registered")
    url = settings.get("registry_url")
    if not url:
        return Area("off", "No registry found")
    action = f"Check that the registry at {url} runs and that the media network reaches it."
    reason = "The NMOS registry isn't found, so controllers that use it can't see the gateway."
    return Area("warn", "Not registered", action, reason)
