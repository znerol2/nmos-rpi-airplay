"""Reads the status file that the status writer keeps, for the views that show it."""

import json
import math
import time

# A status older than this is out of date. The writer writes one every 5 seconds.
MAX_AGE_S = 15
NO_STATUS = "The gateway reports no status. It may be starting or stopped."
OUT_OF_DATE = "The gateway's status is out of date."
STR, NUMBER, FLAG = (str,), (int, float), (bool,)


class Unknown(Exception):
    """A value that the file lacks, or holds as null or of the wrong type."""


def look(status, path):
    """The value at a dotted path, or None."""
    for key in path.split("."):
        status = status.get(key) if isinstance(status, dict) else None
    return status


def need(status, path, kind=STR, allowed=None):
    value = look(status, path)
    # type() and not isinstance(): a flag must not pass as a number.
    if type(value) not in kind or (allowed and value not in allowed):
        raise Unknown(path)
    if kind is NUMBER and not math.isfinite(value):
        raise Unknown(path)
    return value


def read_status(path):
    """The status file's content, the note that says why there is none, and its age in seconds.
    A file that is missing, broken or out of date gives an empty status: every value then reads
    Unknown. The age is None when the file gives none."""
    try:
        with open(path) as f:
            status = json.load(f)
        if status["schema"] != 1 or not math.isfinite(status["written_boottime_s"]):
            raise ValueError(path)
    except (OSError, ValueError, KeyError, TypeError):
        return {}, NO_STATUS, None
    # The wall clock steps when ptp4l sets it, so the age counts on the boot clock.
    age = time.clock_gettime(time.CLOCK_BOOTTIME) - status["written_boottime_s"]
    if not 0 <= age <= MAX_AGE_S:
        return {}, OUT_OF_DATE, age
    return status, "", age
