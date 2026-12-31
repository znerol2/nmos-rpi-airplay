"""Tracks the apply unit for the page: "applying", "failed" or "idle".

The page asks systemd at most once in 5 seconds, so a crowd of refreshing phones costs one call.
A change asks again at once, and so does the first read after the page's own start.
"""

import subprocess
import time

UNIT = "aes67-apply.service"
KEEP_ANSWER_S = 5
# systemd takes up a start without waiting a moment later. Until then the start counts as running,
# but only this long, in case it never does.
START_LIMIT_S = 60

# The time of the page's last start of the unit, and the last answer with its time.
last_start = None
last_answer = None
# True after systemctl refused a start, until a start goes through.
start_refused = False


def now():
    """The clock, kept in a function so that tests can move time on."""
    return time.monotonic()


def state(ask_now=False):
    global last_answer
    # Views read the answer in their own threads while a post's start may clear it.
    answer = last_answer
    if ask_now or answer is None or now() - answer[0] >= KEEP_ANSWER_S:
        answer = (now(), ask_systemd())
        last_answer = answer
    return answer[1]


def ask_systemd():
    command = ["systemctl", "show", "--property=ActiveState,StateChangeTimestampMonotonic", UNIT]
    result = subprocess.run(command, capture_output=True, text=True)
    properties = dict(line.partition("=")[::2] for line in result.stdout.splitlines())
    unit_state = properties.get("ActiveState")
    changed_us = properties.get("StateChangeTimestampMonotonic", "")
    # Without a clear answer, the page starts no second run.
    if result.returncode != 0 or not unit_state or not changed_us.isdecimal():
        return "applying"
    if unit_state in ("activating", "deactivating") or start_is_waiting(int(changed_us)):
        return "applying"
    if unit_state == "failed":
        return "failed"
    return "idle"


def start_is_waiting(changed_us):
    """Whether the unit hasn't changed state since the page's last start, which is recent.
    systemd counts in µs of the same monotonic clock."""
    if last_start is None or now() - last_start >= START_LIMIT_S:
        return False
    return changed_us < last_start * 10**6


def start(unit=UNIT):
    """Starts the unit without waiting for it. Returns systemctl's error, or None on success.
    A started reboot counts as a waiting apply too, so no change begins before the board goes
    down."""
    global last_start, last_answer, start_refused
    # The time comes first: a state change after it means the unit took up this start.
    started = now()
    command = ["systemctl", "--no-block", "start", unit]
    result = subprocess.run(command, capture_output=True, text=True)
    start_refused = result.returncode != 0
    if start_refused:
        return result.stderr.strip()
    last_start = started
    last_answer = None
    return None
