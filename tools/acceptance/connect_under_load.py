#!/usr/bin/env python3
"""Load test with AirPlay connects. Run it on the Mac. Each round applies the load mix of
stress.py and runs one AirPlay connect and disconnect cycle from the Mac.

Usage: PI_HOST=<pi> python3 -I tools/acceptance/connect_under_load.py ROUNDS
AIRPLAY_CONNECT, AIRPLAY_DISCONNECT, EXPECT_GROUP and EXPECT_PORT are as in connect_cycles.py.

Each round starts the load (2 saturating ssh file pulls, 1 ssh login every 0.5 s, 4 busy loops
on the Pi), runs `connect_cycles.py 1`, reads the state of the load, stops it and prints the
result row of that cycle as JSON.
connect_cycles.py reads the counters before the connect, after it and after the disconnect.
The load runs until the cycle ends (about 3 to 4 minutes). No Pi command runs during a round
except the load and connect_cycles.py itself.
It needs /tmp/bigfile on the Pi (5 MB). It creates the file if it is missing.
The last line is RESULT PASS, FAIL or INVALID (see acceptance.py). A round passes when
connect_cycles.py passes (zero-counter rules and no sink xrun) and the load ran for the whole
round: no generator died or failed every command, the pull file exists, the load average on the Pi
is high enough, and no load process was left on the Pi. A connect_cycles.py run without a RESULT
line that matches its exit code makes the round INVALID.
"""
import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import acceptance
import board
import stress_load
import stress_pi
from acceptance import Verdict

# The busy loops end by themselves after this, in case this computer goes away. It is longer
# than the longest connect_cycles.py run, which run_round() stops at 600 s.
HOG_LIMIT_SECONDS = 660


def result_line(run):
    lines = [line for line in run.out.splitlines() if line.startswith("RESULT")]
    return lines[-1] if lines else run.err.strip()[-200:]


def child_status(run):
    """The verdict on the last line connect_cycles.py printed, when its exit code agrees, or None. A
    RESULT line on standard error doesn't count."""
    lines = run.out.strip().splitlines()
    words = lines[-1].split() if lines else []
    status = words[1].rstrip(":") if words[:1] == ["RESULT"] and len(words) > 1 else None
    return status if acceptance.EXIT_CODE.get(status) == run.rc else None


def check_round(v, round_):
    """One round: the cycle run gave a row and a PASS, and the load ran as the mix says."""
    cycles = round_["cycles"]
    status = child_status(cycles)
    v.need(round_["row"] is not None, "connect_cycles.py printed no result row")
    v.need(
        status in ("PASS", "FAIL"),
        f"connect_cycles.py gave no PASS or FAIL (exit {cycles.rc}): {result_line(cycles)}",
    )
    v.meet(status != "FAIL", f"connect_cycles.py: {result_line(cycles)}")
    stress_load.check_load(v, round_["load"], "mix")


def judge(rounds, wanted, v=None):
    v = v or Verdict()
    v.need(wanted > 0 and len(rounds) == wanted, f"{len(rounds)} rounds, expected {wanted}")
    for i, round_ in enumerate(rounds, 1):
        sub = Verdict(v.limits)
        check_round(sub, round_)
        v.merge(sub, f"round {i}")
    return v


def ensure_bigfile():
    size = board.parse_int(stress_pi.ssh(f"stat -c %s {stress_load.BIGFILE}").out)
    if size != stress_load.BIGFILE_BYTES:
        stress_pi.read(f"head -c {stress_load.BIGFILE_BYTES} /dev/urandom > {stress_load.BIGFILE}")


def run_round(index):
    load_start = time.strftime("%H:%M:%S")
    started = stress_load.start_load("mix", HOG_LIMIT_SECONDS)
    try:
        cycles = board.run_command(
            [sys.executable, "-I", os.path.join(HERE, "connect_cycles.py"), "1"], timeout=600
        )
        load = stress_load.read_load(started)
    finally:
        left = stress_load.stop_load(started)
    load["left"] = left
    rows = [json.loads(line) for line in cycles.out.splitlines() if line.startswith("{")]
    row = rows[0] if rows else None
    if row:
        row.update(round=index, load_start=load_start)
    return dict(row=row, cycles=cycles, load=load)


def main():
    wanted = acceptance.count_arg(1, "ROUNDS")
    acceptance.setting("AIRPLAY_CONNECT", "a command that starts AirPlay playback to the gateway")
    acceptance.setting("AIRPLAY_DISCONNECT", "a command that ends AirPlay playback to the gateway")
    acceptance.expected_stream()  # connect_cycles.py needs it; check it before the load starts
    v = Verdict()
    rounds = []
    with v.guard():
        ensure_bigfile()
        for i in range(1, wanted + 1):
            rounds.append(run_round(i))
            acceptance.save_raw(f"connect-under-load-{i}", rounds[-1])
            shown = rounds[-1]["row"] or {"round": i, "error": result_line(rounds[-1]["cycles"])}
            print(json.dumps(shown), flush=True)
            time.sleep(20)
    judge(rounds, wanted, v).finish()


if __name__ == "__main__":
    main()
