"""What the sender may do in each state of the PTP clock, under the strict or the fallback mode.

Strict mode sends only on PTP time. The sender keeps sending through holdover, the adapter stops
it when the clock turns invalid, and starts it again once the clock is valid. Fallback mode keeps
the sender going on its own clock once holdover ends, and its SDP names that clock instead of the
grandmaster. Either way, the published clock gives the UTC offset and generation a start sends.

When ptp4l is back in SLAVE far from the grandmaster, it slews the clock in, and the stream's
rate moves with it. Fallback mode stops the sender while that offset is over PULL_LIMIT_NS.
Strict mode needs no such rule, because its clock is invalid until it has settled.
"""

# A first estimate of how far off the PTP clock a stream's rate may move, until a board test
# measures how fast ptp4l pulls the clock in.
PULL_LIMIT_NS = 1_000_000


def pulling(clock, poll):
    """True while ptp4l, back in SLAVE, pulls an invalid clock in from more than the limit. A
    clock back from holdover is valid again, and a valid clock follows the strict rules."""
    in_slave = poll is not None and poll["port_state"] == "SLAVE"
    pulled = in_slave and abs(poll["offset_ns"]) > PULL_LIMIT_NS
    return clock["state"] == "invalid" and pulled


def sender_clock(mode, clock):
    """The clock the SDP names: ptp for the published grandmaster, internal for the sender's own
    clock. Before the first valid clock there is no grandmaster to name."""
    if clock["generation"] == 0:
        return "internal"
    if mode == "fallback" and clock["state"] == "invalid":
        return "internal"
    return "ptp"


def start_refusal(mode, clock, poll):
    """Why a sender start must wait, or None when it may start now. Fallback mode only needs a
    published clock, so it allows a start in holdover and while the clock is invalid."""
    state = clock["state"]
    if state != "valid" and (mode == "strict" or clock["generation"] == 0):
        return f"the PTP clock is not valid ({state}): the sender will not start"
    if mode == "fallback" and pulling(clock, poll):
        offset = poll["offset_ns"]
        return f"ptp4l is pulling the clock in from {offset} ns: the sender will not start"
    return None


def next_command(mode, clock, poll, enabled, running):
    """The command that brings the sender in line with the clock: start, stop, restart, or None.
    running is the sender's status reply, or None when it doesn't answer. A start sends the
    published clock; while the sender sends with the same UTC offset, it only relabels the
    generation. Another UTC offset needs a restart, because the sender's timestamps depend on it.
    IS-05 owns a sender that is not enabled: it only gets a stop while it still sends."""
    if running is None:
        return None
    sending = running["sending"]
    if not enabled:
        # A start whose reply was lost fails its PATCH, but the sender may be sending anyway.
        return "stop" if sending else None
    if mode == "strict" and clock["state"] != "valid":
        return "stop" if sending and clock["state"] == "invalid" else None
    if mode == "fallback" and pulling(clock, poll):
        return "stop" if sending else None
    if not sending:
        return "start"
    if clock["state"] != "valid":
        return None
    if running["utc_offset"] != clock["utc_offset"]:
        return "restart"
    if running["clock_generation"] != clock["generation"]:
        return "start"
    return None
