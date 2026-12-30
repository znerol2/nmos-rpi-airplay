#!/usr/bin/env python3
"""Sender rate test: judges the rate ratio and the FIFO fill from the sender's log.

Usage: python3 -I tools/acceptance/sender_log_check.py [LOGFILE]
Without LOGFILE it reads standard input.
The log is the sender's output, one line every 10 s, from the first to the last line of one
session. A line looks like:
t=1880s packets=15040000 fifo_ms=46.0 ratio_ppm=-295.3 underflow=0 overflow=0 ...
The first sender_startup_seconds (120) of the log, counted from its first t, are start-up: their
ratio and FIFO fill are not judged. After that the lines go into blocks of sender_block_seconds
(60), six lines each, and a last partial block is dropped. The mean ratio_ppm of each block
must be within sender_block_ppm (300). Each later line's fifo_ms must be within 30 to 80 ms, and
underflow must stay what the first line says. The largest single |ratio_ppm| after start-up
is printed, not judged.
The last line is RESULT PASS, FAIL or INVALID (see acceptance.py). It is INVALID when a line is
malformed or the log has no full block after the start-up.
"""
import os, re, statistics, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import acceptance
from acceptance import Verdict

LOG_SECONDS = 10  # the sender logs a line every 10 s
LINE = re.compile(r"t=(\d+)s .*?fifo_ms=(-?[\d.]+) ratio_ppm=(-?[\d.]+) underflow=(\d+)\b")


def parse(text):
    """The sender's log lines as (t, fifo_ms, ratio_ppm, underflow), or None for a bad line."""
    match = LINE.match(text.strip())
    if not match:
        return None
    t, fifo, ratio, under = match.groups()
    return int(t), float(fifo), float(ratio), int(under)


def blocks(rows, start, length):
    """The ratios of each full block of `length` seconds from `start` seconds on."""
    groups = {}
    for t, _, ratio, _ in rows:
        if t - rows[0][0] >= start:
            groups.setdefault((t - rows[0][0] - start) // length, []).append(ratio)
    full = length // LOG_SECONDS
    return [ratios for _, ratios in sorted(groups.items()) if len(ratios) == full]


def check_lines(v, rows):
    low, high = v.lim("sender_fifo_min_ms"), v.lim("sender_fifo_max_ms")
    start = v.lim("sender_startup_seconds")
    for t, fifo, _, under in (row for row in rows if row[0] - rows[0][0] >= start):
        v.meet(low <= fifo <= high, f"t={t}s: fifo_ms {fifo:g} outside {low:g} to {high:g}")
    v.meet(
        all(row[3] == rows[0][3] for row in rows),
        f"underflow rose from {rows[0][3]} to {max(row[3] for row in rows)}",
    )


def check_blocks(v, rows):
    start, length = v.lim("sender_startup_seconds"), v.lim("sender_block_seconds")
    full = blocks(rows, start, length)
    if not v.need(full, f"no full {length:g} s block after {start:g} s of start-up"):
        return
    limit = v.lim("sender_block_ppm")
    for number, ratios in enumerate(full, 1):
        mean = statistics.mean(ratios)
        v.meet(abs(mean) <= limit, f"block {number}: mean ratio {mean:.1f} ppm, limit {limit:g}")
    judged = [abs(r) for t, _, r, _ in rows if t - rows[0][0] >= start]
    print(f"largest single |ratio_ppm| after start-up: {max(judged):g}")


def judge(lines, v=None):
    v = v or Verdict()
    rows = [parse(text) for text in lines if text.strip()]
    if not v.need(rows and all(rows), "the log is empty or has a malformed line"):
        return v
    check_lines(v, rows)
    check_blocks(v, rows)
    return v


def main():
    if len(sys.argv) > 2:
        acceptance.stop("usage: sender_log_check.py [LOGFILE]")
    try:
        source = open(sys.argv[1]) if len(sys.argv) == 2 else sys.stdin
        with source:
            lines = source.read().splitlines()
    except OSError as error:
        acceptance.stop(f"cannot read the log: {error}")
    judge(lines).finish()


if __name__ == "__main__":
    main()
