#!/usr/bin/env python3
"""PTP convergence test: restarts aes67-ptp N times and measures each lock. Runs on the Mac.

usage: printf '%s\n' "$SUDO_PW" | PI_HOST=me@192.0.2.177 \
       python3 -I tools/acceptance/ptp_restart_check.py [N] [POST_SECONDS]
PI_HOST is the SSH destination as ssh takes it: an address, user@address or an alias from your
ssh config.

Per restart it reports the seconds from the first INITIALIZING line of the new ptp4l to the
first 's2' line, the number of announce receipt timeouts, and the median and 99th percentile of
the absolute offset (in us) over POST_SECONDS after the lock.
N and POST_SECONDS replace the limits ptp_restarts (5) and ptp_post_seconds (180). To change a
limit, set AES67_LIMITS (see acceptance.py).
The script reads the sudo password from standard input and passes it to sudo -S on standard
input. It never stores it.
The test passes when every restart reaches s2 within 120 s and the 99th percentile of the
offset is under 150 us. It is INVALID when a command fails, when the log does not show the start
of the new ptp4l (same process, stale, partial or rotated log), or when the window has fewer
samples than expected or a gap in their times.
"""
import os, re, statistics, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import acceptance
import board
from acceptance import Verdict

LOCK_WAIT_SECONDS = 300


def journal_command(epoch):
    """Reads ptp4l's journal lines from epoch on, the gateway's clock in seconds just before the
    restart, so a long uptime adds nothing to each poll."""
    return f"journalctl -u aes67-ptp.service -o cat --no-pager --since @{epoch}"


def ssh(cmd, stdin=None, timeout=60):
    host = acceptance.setting("PI_HOST", "the gateway's SSH destination")
    return board.ssh(host, cmd, stdin, timeout)


def parse(text, since=0.0):
    """Returns (t_init, t_lock or None, announce_timeouts, [(t, offset_ns)] from the lock on).
    It reads the first start of ptp4l at or after the log time `since`."""
    t_init = None
    t_lock = None
    timeouts = 0
    rows = []
    for line in text.splitlines():
        m = re.match(r"ptp4l\[(\d+\.\d+)\]: (.*)", line)
        if not m or float(m.group(1)) < since:
            continue
        t = float(m.group(1))
        body = m.group(2)
        if t_init is None:
            if "INITIALIZING to LISTENING" in body and "ptpmv0" in body:
                t_init = t
            continue
        if "ANNOUNCE_RECEIPT_TIMEOUT_EXPIRES" in body:
            timeouts += 1
        offset = re.match(r"master offset\s+(-?\d+) (s\d) freq", body)
        if offset and offset.group(2) == "s2":
            t_lock = t_lock if t_lock is not None else t
            rows.append((t, int(offset.group(1))))
    return t_init, t_lock, timeouts, rows


def summarize(parsed, post):
    """The numbers of one restart, or None when the log shows no start or no lock."""
    t_init, t_lock, timeouts, rows = parsed
    if t_init is None or t_lock is None:
        return None
    window = sorted(abs(o) for t, o in rows if t_lock <= t <= t_lock + post)
    stats = dict(lock=round(t_lock - t_init, 1), timeouts=timeouts, n=len(window))
    if window:
        stats["med_us"] = round(statistics.median(window) / 1000, 1)
        stats["p99_us"] = round(window[int(0.99 * len(window)) - 1] / 1000, 1)
        stats["max_us"] = round(window[-1] / 1000, 1)
    return stats


def parse_sample(sample):
    return parse(sample["log"], (sample["uptime"] or 0) - 1)


def check_process(v, name, sample):
    new = sample["new"]
    v.need(new is not None, f"{name}: no ptp4l process after the restart")
    same_as_before = board.same_process(new, sample["before"])
    v.need(not same_as_before, f"{name}: ptp4l has the pid and start time it had before")
    v.need(board.same_process(new, sample["end"]), f"{name}: ptp4l restarted in the window")


def check_restart(v, name, sample):
    v.all_ran(sample["runs"], f"{name} ")
    check_process(v, name, sample)
    parsed = parse_sample(sample)
    if not v.need(parsed[0] is not None, f"{name}: no start of the new ptp4l in the log"):
        return
    if not v.meet(parsed[1] is not None, f"{name}: no s2 lock after the start"):
        return
    post = v.lim("ptp_post_seconds")
    stats = summarize(parsed, post)
    v.meet(stats["lock"] <= v.lim("ptp_lock_seconds"), f"{name}: lock after {stats['lock']} s")
    expected = post * v.lim("ptp_samples_per_second")
    t_lock, rows = parsed[1], parsed[3]
    times = [t for t, _ in rows if t_lock <= t <= t_lock + post]
    what = f"{name}: offsets in {post} s after the lock"
    counted = v.window(stats["n"], expected, what)
    covered = v.covered(times, t_lock, t_lock + post, what)
    if counted and covered:
        limit = v.lim("ptp_p99_us")
        v.meet(stats["p99_us"] < limit, f"{name}: offset p99 {stats['p99_us']} us, limit {limit}")


def judge(restarts, v=None):
    v = v or Verdict()
    wanted = v.lim("ptp_restarts")
    v.need(wanted > 0 and len(restarts) == wanted, f"{len(restarts)} restarts, expected {wanted}")
    for i, sample in enumerate(restarts, 1):
        check_restart(v, f"restart {i}", sample)
    return v


def wait_for_lock(since, epoch, runs):
    """Reads the log every 3 s until the new ptp4l reaches s2, or gives up."""
    start = time.time()
    while time.time() - start < LOCK_WAIT_SECONDS:
        time.sleep(3)
        runs["log"] = ssh(journal_command(epoch))
        if parse(runs["log"].out, since)[1] is not None:
            return


def collect_restart(password, post):
    runs = {}
    runs["uptime"] = ssh("cut -d' ' -f1 /proc/uptime; date +%s")
    runs["before"] = ssh(board.proc_command("ptp4l"))
    before = board.parse_proc(runs["before"].out)
    clock = runs["uptime"].out.split()
    uptime = float(clock[0]) if clock else None
    epoch = int(clock[1]) - 1 if len(clock) > 1 else 0
    runs["restart"] = ssh("sudo -S -p '' systemctl restart aes67-ptp", password + "\n", 120)
    t_restart = time.time()
    runs["new"] = board.new_process(ssh, "ptp4l", before)
    wait_for_lock((uptime or 0) - 1, epoch, runs)
    time.sleep(post)
    runs["log"] = ssh(journal_command(epoch))
    runs["end"] = ssh(board.proc_command("ptp4l"))
    return dict(
        runs=runs,
        uptime=uptime,
        before=before,
        new=board.parse_proc(runs["new"].out),
        end=board.parse_proc(runs["end"].out),
        log=runs["log"].out,
        t_restart=t_restart,
    )


def main():
    v = Verdict()
    for index, name in ((1, "ptp_restarts"), (2, "ptp_post_seconds")):
        v.limits[name] = acceptance.count_arg(index, name, default=v.limits[name])
    password = sys.stdin.readline().strip()
    restarts = []
    for i in range(1, v.lim("ptp_restarts") + 1):
        sample = collect_restart(password, v.lim("ptp_post_seconds"))
        restarts.append(sample)
        acceptance.save_raw(f"ptp-restart-{i}", sample)
        print(
            f"restart {i}: {summarize(parse_sample(sample), v.lim('ptp_post_seconds'))}", flush=True
        )
    judge(restarts, v).finish()


if __name__ == "__main__":
    main()
