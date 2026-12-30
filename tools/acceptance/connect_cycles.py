#!/usr/bin/env python3
"""Runs AirPlay connect and disconnect cycles against a gateway and counts the receiver and sink
errors around each one. Run it on the computer that plays to the gateway.

Usage: AIRPLAY_CONNECT=<command> AIRPLAY_DISCONNECT=<command> \
       python3 -I tools/acceptance/connect_cycles.py CYCLES
AIRPLAY_CONNECT is a command on this computer that starts AirPlay playback to the gateway, and
AIRPLAY_DISCONNECT one that ends it. Each setup does this its own way, so the repository has none.
PI_HOST must name the gateway (buffer_floor.py reads it). EXPECT_GROUP and EXPECT_PORT name the
stream the receiver must have joined. Each cycle reads the counters (A), lists the AirPlay
sessions 10 s later and runs the connect command right after, reads the counters again (B) 40 s
after the connect starts, and lists the sessions. Then it runs the disconnect command and reads the
counters and sessions a third time (C) 20 s later.
It prints one JSON row per cycle with the counter differences A to B (conn) and B to C (disc),
and starts a cycle every 60 s. The raw readings with their times go to the folder AES67_OUT.
The last line is RESULT PASS, FAIL or INVALID (see acceptance.py). It passes when no cycle has
more underruns, resyncs, lost packets or sink xruns. It is INVALID when a command fails or the
connect or disconnect command times out, when an AirPlay session is open before the connect,
none after it or one after the disconnect, when the receiver restarts or its log shrinks or
stops, when the receiver accepts too few packets between readings, or when the sink xrun counter
or the log size cannot be read.
"""
import json
import os
import shlex
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import acceptance
import board
import buffer_floor
import receiver_rows
from acceptance import Verdict
from connect_cycles_verdict import judge

LOG = buffer_floor.LOG
# The peers of the established AirPlay connections. It fails when ss fails, so that no reading
# counts as "no session".
SESSIONS = (
    "out=$(ss -tn state established '( sport = :7000 )') && "
    "echo \"$out\" | tail -n +2 | awk '{print $4}'"
)
COUNTERS = ("under", "slip", "resync", "lost", "late", "over")
SECTION_END = "=====\n"
SWITCH_TIMEOUT_SECONDS = 95
RETRY_PAUSE_SECONDS = 5


def switch_output(setting):
    """Runs the command in AIRPLAY_CONNECT or AIRPLAY_DISCONNECT. A switch can take 90 s or hang,
    so a timeout is retried once. Its exit status doesn't count: an output switcher can report an
    error and still select the output. The AirPlay session on the gateway is the evidence."""
    argv = shlex.split(os.environ[setting])
    for attempt in (1, 2):
        run = board.run_command(argv, timeout=SWITCH_TIMEOUT_SECONDS)
        if not run.err.startswith("TimeoutExpired"):
            return run._replace(out=(run.out + run.err).strip()[:120])
        time.sleep(RETRY_PAUSE_SECONDS)
    return board.Run(-1, "", "timed out twice")


def read_command():
    """One ssh call that prints each value of a reading, with a marker line after each."""
    steps = [
        f"stat -c %s {LOG}",
        board.XRUN_COMMAND,
        "awk '{print $1/1000}' /sys/class/thermal/thermal_zone0/temp",
        board.proc_command("rtp_rx"),
        f"tail -c 3000 {LOG}",
    ]
    return f"; echo {SECTION_END.strip()}; ".join(steps)


def read():
    """One reading of the receiver counters, the sink counter and the receiver process."""
    run = buffer_floor.ssh(read_command())
    reading = dict(run=run, t=time.time())
    sections = run.out.split(SECTION_END)
    rows = (
        receiver_rows.current_rows(receiver_rows.parse(sections[-1])) if len(sections) == 5 else []
    )
    if run.rc != 0 or not rows:
        return reading
    size, xrun, temp, proc, _ = sections
    reading.update(
        off=board.parse_int(size),
        xr=board.parse_int(xrun),
        temp=float(temp or "nan"),
        proc=board.parse_proc(proc),
        rx_t=rows[-1]["t"],
        accepted=int(receiver_rows.accepted(rows[-1])),
        **{name: int(rows[-1][name]) for name in COUNTERS},
    )
    return reading


def sessions():
    run = buffer_floor.ssh(SESSIONS)
    return run, " ".join(run.out.split())


def window(a, b):
    """The slowest graph cycle and the lowest pre-buffer between two readings, and the command."""
    run = buffer_floor.ssh(f"tail -c +{a['off'] + 1} {LOG} | head -c {b['off'] - a['off']}")
    rows = receiver_rows.parse(run.out)
    if not rows:
        return run, dict(cyc_max=None, pre_min=None)
    cycles = [r["cyc_max_ms"] for r in rows]
    return run, dict(cyc_max=max(cycles), pre_min=min(r["pre_min_ms"] for r in rows))


def diff(a, b):
    d = {k: b[k] - a[k] for k in COUNTERS}
    d["xr"] = b["xr"] - a["xr"]
    d["temp_c"] = b["temp"]
    return d


def row(cycle, status):
    """The JSON row of one cycle: the verdict and the counter differences."""
    A, B, C = cycle["A"], cycle["B"], cycle["C"]
    out = dict(
        cycle=cycle["cycle"],
        status=status,
        throttled=cycle["runs"]["throttled"].out.strip(),
        connect=cycle["connect"].out,
        session=cycle["session_b"],
        disconnect=cycle["disconnect"].out,
    )
    if all("accepted" in r and r["xr"] is not None for r in (A, B, C)):
        out["conn"] = dict(diff(A, B), **cycle["window_conn"])
        out["disc"] = dict(diff(B, C), **cycle["window_disc"])
    return out


def run_cycle(index, expect):
    """One connect and disconnect, with a reading before, during and after."""
    cycle = dict(cycle=index, expect=expect, runs={})
    cycle["runs"]["throttled"] = buffer_floor.ssh("vcgencmd get_throttled")
    cycle["A"] = read()
    time.sleep(10)
    # Right before the connect, so that a session someone opens in the pause isn't taken for ours.
    cycle["runs"]["session_a"], cycle["session_a"] = sessions()
    cycle["t_conn"] = time.time()
    cycle["connect"] = switch_output("AIRPLAY_CONNECT")
    time.sleep(max(0, 40 - (time.time() - cycle["t_conn"])))
    cycle["B"] = read()
    cycle["runs"]["session_b"], cycle["session_b"] = sessions()
    cycle["disconnect"] = switch_output("AIRPLAY_DISCONNECT")
    time.sleep(20)
    cycle["C"] = read()
    cycle["runs"]["session_c"], cycle["session_c"] = sessions()
    add_windows(cycle)
    return cycle


def add_windows(cycle):
    for key, (first, second) in dict(conn="AB", disc="BC").items():
        a, b = cycle[first], cycle[second]
        if a.get("off") is None or b.get("off") is None or b["off"] < a["off"]:
            cycle[f"window_{key}"] = dict(cyc_max=None, pre_min=None)
            continue
        cycle["runs"][f"window_{key}"], cycle[f"window_{key}"] = window(a, b)


def main():
    wanted = acceptance.count_arg(1, "CYCLES")
    acceptance.setting("AIRPLAY_CONNECT", "a command that starts AirPlay playback to the gateway")
    acceptance.setting("AIRPLAY_DISCONNECT", "a command that ends AirPlay playback to the gateway")
    expect = acceptance.expected_stream()
    v = Verdict()
    cycles = []
    for i in range(1, wanted + 1):
        cycle = run_cycle(i, expect)
        cycles.append(cycle)
        acceptance.save_raw(f"cycles-{i}", cycle)
        print(json.dumps(row(cycle, judge([cycle], 1, Verdict(v.limits)).status)), flush=True)
        time.sleep(max(0, 60 - (time.time() - cycle["t_conn"])))
    judge(cycles, wanted, v).finish()


if __name__ == "__main__":
    main()
