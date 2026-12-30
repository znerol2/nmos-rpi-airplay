#!/usr/bin/env python3
"""Receiver buffer floor test. Run it on the Mac. One run restarts the receiver with a chosen
buffer, waits a fixed time and reads the counters. It finds the smallest buffer that runs cleanly.

  python3 -I buffer_floor.py LABEL TARGET_US SECONDS   override the target (needs the wrapper below)
  python3 -I buffer_floor.py LABEL keep SECONDS        keep the target as the gateway has it set
                                                       (no wrapper, no override file)

The override needs these files on the Pi 3: /run/aes67-gateway/rtp_rx.bin (the real binary) and
/run/aes67-gateway/rtp_rx (a wrapper that adds --target-us from
/run/aes67-gateway/captures/rx-target-us). The run restarts only rtp_rx, with the command in
RECEIVER_RESTART (split like a shell line), so each setup restarts it through its own NMOS
controller. The tool reads one line from standard input, the controller password, and gives it to
that command on its standard input. The command must print OK first, then anything. SECONDS must
be 300 or less, and at least the start-up seconds plus the steady seconds (15 + 30 by default).
Set PI_HOST, the SSH destination as ssh takes it (an address, user@address or an alias from your
ssh config), RECEIVER_RESTART, and the stream the receiver must have joined: EXPECT_GROUP and
EXPECT_PORT, and EXPECT_SOURCE when the receiver command line carries --source.
It prints one JSON line with the counters of the run and appends it to floor-results.jsonl in
the folder AES67_OUT. The counters are also split at 15 s after the receiver start (fields
*_first15 and *_after15), because a run passes with 0 underruns, 0 lost, 0 late, 0 slips and 0
resyncs after the first 15 s. The raw log and the time of each command go to AES67_OUT as well.
The last line is RESULT PASS, FAIL or INVALID (see acceptance.py). The run is INVALID when a
command fails, when the counters do not come from the new receiver process, when the complete
counter rows don't cover the window or leave a gap, when too few packets were accepted in total
or in any second after the start-up (packets from another sender, of another type or malformed
don't count), or when the sink xrun counter cannot be read.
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
from acceptance import Verdict
from receiver_rows import current_rows, parse, summarize
from buffer_floor_verdict import judge, long_enough

LOG = "/run/aes67-gateway/run/rx.log"
TARGET_FILE = "/run/aes67-gateway/captures/rx-target-us"


def ssh(cmd, timeout=60):
    host = acceptance.setting("PI_HOST", "the gateway's SSH destination")
    return board.ssh(host, cmd, timeout=timeout)


def restart_command():
    what = "the command that restarts the receiver, through your NMOS controller"
    return shlex.split(acceptance.setting("RECEIVER_RESTART", what))


def read_number(run):
    return board.parse_int(run.out) if run.rc == 0 else None


def restart_receiver(runs, secs, target_us, password):
    """Restarts the receiver with the controller `password` and waits until it is `secs` old.
    Returns the process before and after the restart, and the time of the restart."""
    if target_us:
        runs["target"] = ssh(f"echo {target_us} > {TARGET_FILE}")
    runs["before"] = ssh(board.proc_command("rtp_rx"))
    runs["log_start"] = ssh(f"stat -c %s {LOG}")
    runs["xr_start"] = ssh(board.XRUN_COMMAND)
    runs["restart"] = board.run_command(restart_command(), password + "\n")
    started = time.time()
    before = board.parse_proc(runs["before"].out)
    runs["after"] = board.new_process(ssh, "rtp_rx", before)
    after = board.parse_proc(runs["after"].out)
    runs["age"] = ssh(f"ps -o etimes= -p {after.pid if after else 0}")
    time.sleep(max(0, secs - (read_number(runs["age"]) or 0)))
    return before, after, started


def read_end(runs, log_start):
    """Reads the log slice of the run, the log size, the process and the sink counter."""
    runs["slice"] = ssh(f"tail -c +{(log_start or 0) + 1} {LOG}")
    runs["log_end"] = ssh(f"stat -c %s {LOG}")
    runs["end"] = ssh(board.proc_command("rtp_rx"))
    runs["xr_end"] = ssh(board.XRUN_COMMAND)


def collect(label, secs, target_us, expect, password):
    """Restarts the receiver, waits until it is `secs` old and reads everything the verdict
    needs."""
    runs = {}
    before, after, started = restart_receiver(runs, secs, target_us, password)
    log_start = read_number(runs["log_start"])
    read_end(runs, log_start)
    return dict(
        label=label,
        secs=secs,
        target_us=target_us,
        runs=runs,
        before=before,
        after=after,
        end=board.parse_proc(runs["end"].out),
        log_start=log_start,
        log_end=read_number(runs["log_end"]),
        rows=parse(runs["slice"].out),
        xr_start=read_number(runs["xr_start"]),
        xr_end=read_number(runs["xr_end"]),
        expect=expect,
        started=started,
    )


def record(out):
    with open(os.path.join(acceptance.out_folder(), "floor-results.jsonl"), "a") as f:
        f.write(json.dumps(out) + "\n")


def main():
    if len(sys.argv) != 4:
        acceptance.stop("usage: buffer_floor.py LABEL TARGET_US|keep SECONDS")
    label, target = sys.argv[1], sys.argv[2]
    target_us = 0 if target == "keep" else acceptance.count_arg(2, "TARGET_US")
    secs = acceptance.count_arg(3, "SECONDS", most=300)
    v = Verdict()
    if not long_enough(v, secs):
        acceptance.stop(f"SECONDS must leave a steady window after the start-up, not {secs}")
    expect = acceptance.expected_stream()
    restart_command()  # stops here, before any ssh, when the setting is missing
    password = sys.stdin.readline().strip()
    sample = collect(label, secs, target_us, expect, password)
    acceptance.save_raw(f"floor-{label}", sample)
    judge(sample, v)
    if current_rows(sample["rows"]):
        out = dict(summarize(sample, v.lim("startup_seconds")), verdict=v.status)
        print(json.dumps(out))
        record(out)
    v.finish()


if __name__ == "__main__":
    main()
