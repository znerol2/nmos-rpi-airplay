"""Judges the network link, the board temperature and the analog output route."""

import math

from areas import NO_AUDIO, Area
from status_file import NUMBER, Unknown, look, need

ROUTES = {"ap": "AirPlay", "rx": "Network stream", "none": "Nothing"}
ROUTE_VALUES = (*ROUTES, "mixed", "unknown")
ROUTE_NOT_APPLIED = (
    "The last route change didn't apply. Set the route again in the NMOS controller."
)


def link_speed(mbps):
    if mbps < 1000:
        return f"{mbps:g} Mbit/s"
    return f"{round(mbps / 1000, 1):g} Gbit/s"


def network(status, settings, logged_in):
    """The Ethernet link line."""
    speed = need(status, "board.eth_speed_mbps", NUMBER)
    if speed > 0:
        return Area("ok", f"Link up, {link_speed(speed)}")
    if speed < 0:
        raise Unknown("board.eth_speed_mbps")
    reason = f"The Ethernet link is down, {NO_AUDIO}"
    return Area("fail", "Link down", "Check the Ethernet cable and the switch port.", reason)


def board(status, settings, logged_in):
    """A line only while the board is hot, else None."""
    degrees = look(status, "board.temperature_c")
    if type(degrees) not in NUMBER or not math.isfinite(degrees) or degrees < 80:
        return None
    action = "Give the gateway more air, or move it out of the sun."
    return Area("warn", f"Hot, {degrees:.0f} °C", action, "The board is hot.")


def route(status, settings=None, logged_in=False):
    """The analog output route. IS-08 switches the analog output to one route at a time; links
    that match none mean a switch failed."""
    applied = need(status, "route.applied", allowed=ROUTE_VALUES)
    if applied == "mixed":
        reason = "The analog output route didn't apply."
        return Area("fail", "Route not applied", ROUTE_NOT_APPLIED, reason)
    if applied == "unknown":
        raise Unknown("route.applied")
    return Area("off" if applied == "none" else "ok", ROUTES[applied])


def receiver_source(status):
    """The receiver's sender, or any, and its group, as ("from 192.0.2.30", "239.2.30.1:5004")."""
    source = need(status, "receiver.source_ip") or "any sender"
    port = need(status, "receiver.port", NUMBER)
    return f"from {source}", f"{need(status, 'receiver.multicast_ip')}:{port:g}"
