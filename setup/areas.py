"""The Area record that every status line is judged into, and the words the rules share."""

from collections import namedtuple

from status_file import need

# A line's state class, its words, the action shown under it and the readiness sentence it gives
# when it decides the readiness word.
Area = namedtuple("Area", "state value action reason", defaults=("", ""))

UNITS = ("active", "activating", "deactivating", "inactive", "failed")
STOPPED = ("inactive", "failed", "deactivating")

NO_AUDIO = "so no audio reaches the AES67 network."
RESTARTS_ITSELF = (
    "This often follows a save or a crash, and the gateway restarts it by itself. If it stays"
    " stopped for more than a minute, unplug the gateway and plug it back in."
)


def unit(status):
    return need(status, "gateway.unit", allowed=UNITS)
