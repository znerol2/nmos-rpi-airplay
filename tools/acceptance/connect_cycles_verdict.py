"""The verdict of the AirPlay connect cycles: the evidence each cycle needs and the limits."""

import board
from acceptance import Verdict
from receiver_packets import check_packets
from buffer_floor_verdict import check_stream

# The receiver writes a counter row every second. Between two readings its own clock must advance
# as far as the Mac's, within this many seconds, or its log has stopped.
CLOCK_SLACK_SECONDS = 3


def usable(v, name, reading):
    """The reading has counters, a log size and a sink counter."""
    ok = v.ran(reading["run"], f"{name}: counter read")
    ok = v.need(ok and "accepted" in reading, f"{name}: no receiver counters read") and ok
    ok = v.need(ok and reading["off"] is not None, f"{name}: rx.log size not read") and ok
    return (
        v.need(ok and reading["xr"] is not None, f"{name}: sink xrun counter not readable") and ok
    )


def check_log(v, name, before, after):
    """The receiver log grew between two readings, and its clock kept pace with the Mac's."""
    v.need(after["off"] >= before["off"], f"{name}: rx.log shrank, it was rotated or emptied")
    rx, mac = after["rx_t"] - before["rx_t"], after["t"] - before["t"]
    v.need(
        abs(rx - mac) <= CLOCK_SLACK_SECONDS,
        f"{name}: the receiver log advanced {rx:g} s in {mac:.0f} s, it stopped or is stale",
    )


def check_segment(v, name, before, after):
    """The receiver took in the stream between two readings, and its counters did not go down and
    did not increase."""
    check_log(v, name, before, after)
    seconds = after["rx_t"] - before["rx_t"]
    count = after["accepted"] - before["accepted"]
    check_packets(v, after["proc"].args, seconds, count, name)
    for counter, limit in (("under", "max_under"), ("resync", "max_resync"), ("lost", "max_lost")):
        change = after[counter] - before[counter]
        if v.need(change >= 0, f"{name}: {counter} went down, the receiver restarted"):
            v.meet(change <= v.lim(limit), f"{name}: {counter} up by {change}")
    change = after["xr"] - before["xr"]
    if v.need(change >= 0, f"{name}: the sink xrun counter went down, pw.log restarted"):
        v.meet(change <= v.lim("max_sink_xruns"), f"{name}: {change} sink xruns")


def check_cycle(v, name, cycle):
    v.all_ran(cycle["runs"], f"{name} ")
    for step in ("connect", "disconnect"):
        v.need(cycle[step].rc != -1, f"{name}: the {step} command did not run: {cycle[step].err}")
    v.need(not cycle["session_a"], f"{name}: an AirPlay session was open before the connect")
    v.need(cycle["session_b"], f"{name}: no AirPlay session after the connect")
    v.need(not cycle["session_c"], f"{name}: AirPlay session still open after the disconnect")
    readings = [cycle[key] for key in "ABC"]
    if not all([usable(v, f"{name} reading {key}", cycle[key]) for key in "ABC"]):
        return
    procs = [reading["proc"] for reading in readings]
    same = all(board.same_process(procs[0], proc) for proc in procs[1:])
    if not v.need(same, f"{name}: rtp_rx restarted during the cycle"):
        return
    check_stream(v, dict(after=procs[0], expect=cycle["expect"], target_us=0))
    check_segment(v, f"{name} connect", readings[0], readings[1])
    check_segment(v, f"{name} disconnect", readings[1], readings[2])


def judge(cycles, wanted, v=None):
    v = v or Verdict()
    v.need(wanted > 0 and len(cycles) == wanted, f"{len(cycles)} cycles, expected {wanted}")
    for cycle in cycles:
        check_cycle(v, f"cycle {cycle['cycle']}", cycle)
    return v
