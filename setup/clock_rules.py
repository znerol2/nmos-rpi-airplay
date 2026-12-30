"""Judges the PTP clock line: locked, holdover, not locked, or still waiting for the clock."""

import math

from areas import Area, unit
from status_file import FLAG, NUMBER, look, need

PTP_STATES = ("valid", "holdover", "invalid")
PORT_STATES = (
    "INITIALIZING", "FAULTY", "DISABLED", "LISTENING", "PRE_MASTER", "MASTER", "PASSIVE",
    "UNCALIBRATED", "SLAVE", "GRAND_MASTER",
)  # fmt: skip
CLOCKS = ("ptp", "internal")

NOT_LOCKED = "The PTP clock isn't locked."
INTERNAL_CLOCK = "The AES67 sender runs on the gateway's internal clock until PTP locks again."
CHECK_GRANDMASTER = "Check the grandmaster and its network cable."


def domain_place(status, logged_in):
    """Where the grandmaster should run. Before login the page names no setting of the media
    network."""
    domain = look(status, "ptp.domain")
    if logged_in and type(domain) in NUMBER and math.isfinite(domain):
        return f"PTP domain {domain:g}"
    return "the gateway's PTP domain"


def ptp_clock(status, settings, logged_in):
    """The clock line, from the PTP state and the sender's clock."""
    if unit(status) == "activating":
        return starting_clock(status, logged_in)
    state = need(status, "ptp.state", allowed=PTP_STATES)
    if state != "invalid":
        return clock_state(state)
    if need(status, "sender.active", FLAG) and need(status, "sender.clock", allowed=CLOCKS) == (
        "internal"
    ):
        action = "The sender keeps sending on the gateway's internal clock, so receivers can drift."
        return Area("warn", "Not locked", f"{action} {CHECK_GRANDMASTER}", INTERNAL_CLOCK)
    place = domain_place(status, logged_in)
    action = f"Check the Ethernet cable, then check that a grandmaster runs on {place}."
    return Area("fail", "Not locked", action, NOT_LOCKED)


def clock_state(state):
    if state == "valid":
        return Area("ok", "Locked")
    action = f"The grandmaster is gone, and the clock runs on its own for now. {CHECK_GRANDMASTER}"
    reason = "The PTP clock is in holdover until the grandmaster is back."
    return Area("warn", "Holdover", action, reason)


def starting_clock(status, logged_in):
    """During a start the adapter isn't up yet, so ptp4l's own port state tells whether the
    clock follows a grandmaster."""
    place = domain_place(status, logged_in)
    waiting = Area(
        "sync",
        "Waiting for the PTP clock",
        f"If this takes more than 2 minutes, check that a grandmaster runs on {place}.",
        "Waiting for the PTP clock. This usually takes under a minute after a start or a save.",
    )
    if look(status, "ptp.port_state") is None:
        return waiting
    if need(status, "ptp.port_state", allowed=PORT_STATES) != "SLAVE":
        return waiting
    if look(status, "ptp.state") in (None, "invalid"):
        return waiting
    return clock_state(need(status, "ptp.state", allowed=PTP_STATES))
