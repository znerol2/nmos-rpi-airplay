"""The PTP clock state of the adapter, as pure functions of pmc replies and monotonic times.

The adapter polls ptp4l once a second. parse_pmc turns one reply into a poll, and next_clock
steps the clock record with it, by the rules under "Clock" in docs/adapter-contract.md.
The record also holds the published clock: the last one that was valid. Its generation rises
each time a clock becomes valid with another grandmaster or UTC offset than the published one.
The domain is the adapter's own setting, so it never changes.
"""

import re

SETTLE_POLLS = 10
SETTLE_NS = 150_000
OVER_LIMIT_POLLS = 3
# The clock drifts up to 3.8 us/s while it holds over, so 30 s ends about 0.12 ms off PTP, half
# the lock limit.
HOLDOVER_S = 30.0
RECOVERY_S = 15.0


def gm_dashed(identity):
    """001122.fffe.334455 -> 00-11-22-FF-FE-33-44-55, the form ts-refclk uses."""
    digits = identity.replace(".", "").upper()
    return "-".join(digits[i : i + 2] for i in range(0, 16, 2)) if len(digits) == 16 else ""


def parse_pmc(text):
    """One poll from the reply to the adapter's pmc call, or None when a dataset or a field is
    missing. Several datasets repeat field names, so each field is read from its own dataset:
    the UTC offset that ptp4l applies from GRANDMASTER_SETTINGS_NP, and the grandmaster's
    timescale and traceability from TIME_PROPERTIES_DATA_SET."""
    datasets = {}
    for reply in text.split("RESPONSE MANAGEMENT ")[1:]:
        name, _, body = reply.partition("\n")
        datasets[name.strip()] = dict(re.findall(r"^[ \t]+(\w+)[ \t]+(\S+)", body, re.M))
    try:
        properties = datasets["TIME_PROPERTIES_DATA_SET"]
        return {
            "port_state": datasets["PORT_DATA_SET"]["portState"],
            "gmid": gm_dashed(datasets["PARENT_DATA_SET"]["grandmasterIdentity"]),
            "offset_ns": int(datasets["TIME_STATUS_NP"]["master_offset"]),
            "utc_offset": int(datasets["GRANDMASTER_SETTINGS_NP"]["currentUtcOffset"]),
            "timescale": properties["ptpTimescale"] == "1",
            "traceable": properties["timeTraceable"] == "1",
        }
    except (KeyError, ValueError):
        return None


def new_clock(domain):
    return {
        "state": "invalid",
        "gmid": "",
        "domain": domain,
        "utc_offset": None,
        "traceable": False,
        "generation": 0,
        "settle_polls": 0,
        "candidate": None,
        "over_limit_polls": 0,
        "lost_at": None,
        "recovery_until": 0.0,
    }


def next_clock(clock, poll, now, lock_ns, holdover_s=HOLDOVER_S):
    """The clock record after one poll (None for a failed one) at monotonic time now."""
    if clock["state"] == "invalid":
        return settle(clock, poll)
    if clock["state"] == "valid":
        return check_valid(clock, poll, now, lock_ns)
    return check_holdover(clock, poll, now, holdover_s)


def invalid(clock):
    return dict(clock, state="invalid", settle_polls=0, candidate=None, lost_at=None)


def in_slave(poll):
    return poll is not None and poll["port_state"] == "SLAVE"


def other_clock(clock, poll):
    """True when a poll in SLAVE shows another clock than the published one."""
    shown = (poll["gmid"], poll["utc_offset"])
    return shown != (clock["gmid"], clock["utc_offset"]) or not poll["timescale"]


def settle(clock, poll):
    if not (in_slave(poll) and poll["gmid"] and poll["timescale"]):
        return dict(clock, settle_polls=0, candidate=None)
    if abs(poll["offset_ns"]) >= SETTLE_NS:
        return dict(clock, settle_polls=0, candidate=None)
    candidate = (poll["gmid"], poll["utc_offset"])
    count = clock["settle_polls"] + 1 if candidate == clock["candidate"] else 1
    if count < SETTLE_POLLS:
        return dict(clock, settle_polls=count, candidate=candidate)
    generation = clock["generation"]
    if candidate != (clock["gmid"], clock["utc_offset"]):
        generation += 1
    return dict(
        invalid(clock),
        state="valid",
        gmid=poll["gmid"],
        utc_offset=poll["utc_offset"],
        traceable=poll["traceable"],
        generation=generation,
        over_limit_polls=0,
    )


def check_valid(clock, poll, now, lock_ns):
    if not in_slave(poll):
        return dict(clock, state="holdover", lost_at=now)
    if other_clock(clock, poll):
        return invalid(clock)
    over = abs(poll["offset_ns"]) > lock_ns and now >= clock["recovery_until"]
    count = clock["over_limit_polls"] + 1 if over else 0
    if count >= OVER_LIMIT_POLLS:
        return invalid(clock)
    return dict(clock, over_limit_polls=count)


def check_holdover(clock, poll, now, holdover_s):
    if now - clock["lost_at"] >= holdover_s:
        return invalid(clock)
    if not in_slave(poll):
        return clock
    if other_clock(clock, poll):
        return invalid(clock)
    return dict(
        clock, state="valid", lost_at=None, over_limit_polls=0, recovery_until=now + RECOVERY_S
    )
