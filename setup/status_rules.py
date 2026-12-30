"""Judges every status line, in the order the readiness sentence takes "the first area"."""

from areas import Area
from board_rules import board, network, route
from clock_rules import ptp_clock
from service_rules import airplay, nmos, sender
from status_file import Unknown

PART_UNKNOWN = "The gateway reports only part of its status."
ROUTE_UNKNOWN = "The analog output route is unknown."
# Each line's rule and the sentence it gives when it reads Unknown.
RULES = {
    "network": (network, PART_UNKNOWN),
    "clock": (ptp_clock, PART_UNKNOWN),
    "airplay": (airplay, PART_UNKNOWN),
    "sender": (sender, PART_UNKNOWN),
    "route": (route, ROUTE_UNKNOWN),
    "nmos": (nmos, PART_UNKNOWN),
    "board": (board, PART_UNKNOWN),
}


def judge(status, settings, logged_in):
    """Every line's Area by its key. A line that can't be read reads Unknown with no state; the
    board line is None while it doesn't warn."""
    found = {}
    for key, (rule, unknown_reason) in RULES.items():
        try:
            found[key] = rule(status, settings, logged_in)
        except Unknown:
            found[key] = Area("", "Unknown", "", unknown_reason)
    return found
