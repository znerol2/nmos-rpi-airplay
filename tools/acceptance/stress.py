#!/usr/bin/env python3
"""Stress comparison for the gateway. Run it on the Mac. It puts a heavy load on the Pi 3 and
interleaves the configurations (A B A B ...), so that a difference between two settings is not a
random deviation or a drift over time.

Usage: printf '%s\n%s\n' "$SUDO_PASSWORD" "$CONTROLLER_PASSWORD" |
python3 -I tools/acceptance/stress.py MODE CONFIGS ROUNDS TAG [SECONDS]
  MODE     heavy-pull   4 parallel loops that pull a 5 MB file over ssh without a pause (saturates
           the Wi-Fi link)
           heavy-login  2 loops that open and close an ssh login every 0.5 s
           cpu-hog      4 busy loops on the Pi 3 (started over ssh, run under the login session,
                        self-ending)
           mix          all three together
  CONFIGS  comma list of: pinoff, pinon, pinaudio (add +vq to a name, for example pinon+vq: VCHIQ
           kernel threads at FIFO 90)
           On the Pi 4 (no pinning): vanilla (the VCHIQ classes the Pi had at the start),
           vanilla+vq, vanilla-normal (VCHIQ class only).
           Set STRESS_FINAL=vanilla and PI_HOST, RECEIVER_RESTART, GW_SENDER_ID
           pinoff = all units and the dwc_otg interrupt threads may use cores 0 to 3
           pinon  = housekeeping units, user.slice and the dwc_otg interrupt threads limited to
                  cores 0 and 1
           pinaudio = pinon, and the audio service (aes67-gateway: PipeWire, rtp_rx, shairport-sync,
           sender) limited to cores 2 and 3
           (runtime changes with systemctl set-property --runtime and taskset; pinoff and pinon give
           the audio service all four cores)
  ROUNDS   rounds; every round runs each config once, in the given order
  SECONDS  length of one run, 300 at most (default 300)
Each run restarts only rtp_rx (buffer_floor.collect) and prints one RUN line with the verdict, the
counters and the 50th, 95th and 99th percentile of the per-second maximum graph cycle. The script
reads the sudo password from the first line of stdin and passes it to ssh on stdin only. It reads
the controller password from the second line and passes it to the RECEIVER_RESTART command on
stdin only (see buffer_floor.py). At the end it sets the config to pinon (the normal state), or to
the value of the environment variable STRESS_FINAL.
The last line is RESULT PASS, FAIL or INVALID for all runs (see acceptance.py). A run passes when
the receiver has 0 underruns, 0 lost and 0 resyncs after the first 15 s and the sink has 0 xruns.
It is INVALID when a command fails, when the Pi doesn't show a config as applied for every
process and installed unit it changes, when a load generator stopped or none of its ssh commands
worked, when the load did not reach the Pi or some of it was left there after the run, when the
counters are not from the new receiver (see buffer_floor.py; set EXPECT_GROUP and EXPECT_PORT
too), or when the final config could not be restored.
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import acceptance
import board
import buffer_floor
import buffer_floor_verdict
from acceptance import Verdict
from stress_config import BOOTED, CONFIGS, READ_VQ, config, parse_readback, shown
from stress_load import BIGFILE, BIGFILE_BYTES, LOADS, check_load, read_load, start_load, stop_load
from stress_pi import host, read, use_sudo_password


def judge(sample, load, mode, v=None):
    """The load rules: the connect counters and no sink xrun, under a load that really ran."""
    v = v or Verdict()
    buffer_floor_verdict.check_evidence(v, sample)
    check_load(v, load, mode)
    if not v.invalid:
        buffer_floor_verdict.check_counters(
            v, buffer_floor.summarize(sample, v.lim("startup_seconds"))
        )
    return v


def describe(sample, v, mode):
    """The RUN line: the verdict, then the counters and the cycle percentiles when there are any."""
    label = sample["label"]
    if not buffer_floor.current_rows(sample["rows"]):
        return f"RUN {label} {mode}: {v.status} | no counters"
    startup = v.lim("startup_seconds")
    out = buffer_floor.summarize(sample, startup)
    steady = [r for r in buffer_floor.current_rows(sample["rows"]) if r["t"] > startup]
    cyc = sorted(r["cyc_max_ms"] for r in steady) or [out["cyc_max_ms"]]
    pct = lambda q: cyc[min(len(cyc) - 1, int(len(cyc) * q))]
    return (
        f"RUN {label} {mode}: {v.status} | sink xruns {out['sink_xruns']} | cyc p50 {pct(.5):.1f} "
        f"p95 {pct(.95):.1f} p99 {pct(.99):.1f} max {cyc[-1]:.1f} ms | "
        f"secs>14ms {sum(1 for x in cyc if x > 14)} >20ms {sum(1 for x in cyc if x > 20)} | "
        f"pre_min {out['pre_min_ms']} | underruns {out['under_after15']} slips {out['slip']} "
        f"resync {out['resync']} lost {out['lost_after15']} late {out['late_after15']} | "
        f"cpu(rx) {out['cpu']}"
    )


def run(label, mode, secs, expect, controller_password):
    # The busy loops outlast the run: the receiver restart and the readings add to its seconds.
    started = start_load(mode, secs + 120)
    try:
        sample = buffer_floor.collect(label, secs, 0, expect, controller_password)
        load = read_load(started)
    finally:
        left = stop_load(started)
    load["left"] = left
    v = judge(sample, load, mode)
    acceptance.save_raw(f"stress-{label}", dict(sample=sample, load=load))
    if buffer_floor.current_rows(sample["rows"]):
        buffer_floor.record(dict(buffer_floor.summarize(sample), verdict=v.status))
    print(describe(sample, v, mode), flush=True)
    return v


def final_config():
    return os.environ.get("STRESS_FINAL", "pinon")


def restore_config(v):
    """Sets the final config. A config that can't be restored counts in the verdict."""
    try:
        print(f"FINAL config {final_config()}: {shown(config(final_config()))}", flush=True)
    except board.EvidenceError as error:
        v.need(False, f"the final config was not restored: {error}")


def check_arguments():
    if len(sys.argv) not in (5, 6):
        acceptance.stop("usage: stress.py MODE CONFIGS ROUNDS TAG [SECONDS]")
    if sys.argv[1] not in LOADS:
        acceptance.stop(f"MODE must be one of {', '.join(LOADS)}")
    unknown = [c for c in sys.argv[2].split(",") + [final_config()] if c not in CONFIGS]
    if unknown:
        acceptance.stop(f"unknown config {', '.join(unknown)}; use {', '.join(CONFIGS)}")
    host()
    buffer_floor.restart_command()


def main():
    check_arguments()
    mode, configs, tag = sys.argv[1], sys.argv[2].split(","), sys.argv[4]
    rounds = acceptance.count_arg(3, "ROUNDS")
    secs = acceptance.count_arg(5, "SECONDS", default=300, most=300)
    overall = Verdict()
    if not buffer_floor_verdict.long_enough(overall, secs):
        acceptance.stop(f"SECONDS must leave a steady window after the start-up, not {secs}")
    expect = acceptance.expected_stream()
    use_sudo_password(sys.stdin.readline().strip())
    controller_password = sys.stdin.readline().strip()
    try:
        with overall.guard():
            BOOTED.update(parse_readback(read(READ_VQ)))
            read(f"head -c {BIGFILE_BYTES} /dev/urandom > {BIGFILE}")
            for i in range(rounds):
                for c in configs:
                    print(f"CONFIG {c}: {shown(config(c))}", flush=True)
                    label = f"{tag}-{mode}-{c}-r{i + 1}"
                    overall.merge(run(label, mode, secs, expect, controller_password), label)
    finally:
        restore_config(overall)
    overall.finish()


if __name__ == "__main__":
    main()
