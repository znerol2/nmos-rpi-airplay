"""Reads the receiver's counter rows from its log and summarizes a run as one JSON row."""

import re
import time

import acceptance

COUNTERS = ("under", "lost", "late", "slip", "resync")
# The fields of a counter row that the verdict and the summary read. The receiver writes each row
# as two lines once a second; a row without all of them, such as one cut off by the read, is left
# out, and the window check then counts it as missing.
FIELDS = (
    "t pkts lost reorder late bad src_drop pt_drop batch_max late500 cpu svc_max_us "
    "fill_min_ms fill_max_ms under slip slip_max_frames over resync "
    "cyc_min_ms cyc_max_ms pre_min_ms pre_max_ms"
).split()


def parse(text):
    """The complete counter rows in the receiver log text."""
    rows, cur = [], None
    for ln in text.splitlines():
        if ln.startswith("t="):
            cur = {
                k: float(v)
                for k, v in re.findall(r"([\w>]+)=([-\d.]+)", ln.replace("late>500us", "late500"))
            }
        elif ln.startswith("   pw") and cur is not None:
            cur.update({k: float(v) for k, v in re.findall(r"(\w+)=([-\d.]+)", ln)})
            if all(name in cur for name in FIELDS):
                rows.append(cur)
            cur = None
    return rows


def accepted(row):
    """The packets the receiver took into its stream, out of all it read from the socket."""
    return row["pkts"] - row["src_drop"] - row["pt_drop"] - row["bad"]


def current_rows(rows):
    """The rows of the newest receiver process. Its time counter t starts again with each
    process."""
    start = 0
    for i in range(1, len(rows)):
        if rows[i]["t"] <= rows[i - 1]["t"]:
            start = i
    return rows[start:]


def option(args, name):
    found = re.search(rf"--{name} (\S+)", args)
    return found.group(1) if found else None


def effective_target_us(args):
    """The buffer target the receiver runs with: --target-us wins over --target-ms."""
    if option(args, "target-us"):
        return int(option(args, "target-us"))
    return int(option(args, "target-ms")) * 1000 if option(args, "target-ms") else None


def sink_xruns(sample):
    start, end = sample["xr_start"], sample["xr_end"]
    return None if start is None or end is None else end - start


def split_counters(rows, last, startup):
    """Each counter as its count in the start-up seconds (_first15) and after them (_after15)."""
    early = [r for r in rows if r["t"] <= startup]
    e = early[-1] if early else {}
    split = {f"{k}_first15": int(e.get(k, 0)) for k in COUNTERS}
    split.update({f"{k}_after15": int(last[k] - e.get(k, 0)) for k in COUNTERS})
    return split


def cycle_summary(steady):
    cycles = sorted(r["cyc_max_ms"] for r in steady)
    return dict(
        cyc_min_ms=min(r["cyc_min_ms"] for r in steady),
        cyc_max_ms=cycles[-1],
        pre_min_ms=min(r["pre_min_ms"] for r in steady),
        pre_max_ms=max(r["pre_max_ms"] for r in steady),
        cyc_p99_ms=cycles[int(len(cycles) * 0.99) - 1],
    )


def totals(last):
    """The cumulative counters of the last row. The fields keep the order of the JSON row."""
    out = dict(secs=round(last["t"]), pkts=int(last["pkts"]), accepted=int(accepted(last)))
    for name in ("lost", "late", "reorder", "under", "slip", "slip_max_frames", "over", "resync"):
        out[name] = int(last[name])
    out.update(fill_min_ms=last["fill_min_ms"], fill_max_ms=last["fill_max_ms"])
    for name in ("late500", "batch_max", "svc_max_us"):
        out[name] = int(last[name])
    out["cpu"] = last["cpu"]
    return out


def summarize(sample, startup=None):
    """The counters of the run as one JSON row, split at the end of the start-up seconds."""
    startup = startup if startup is not None else acceptance.load_limits()["startup_seconds"]
    rows = current_rows(sample["rows"])
    last = rows[-1]  # the counters are cumulative from the start of the process
    steady = [r for r in rows if r["t"] > startup] or rows
    args = sample["after"].args if sample["after"] else ""
    return dict(
        label=sample["label"],
        target_us=effective_target_us(args) or 0,
        **totals(last),
        **cycle_summary(steady),
        sink_xruns=sink_xruns(sample),
        cmd=args[-60:],
        **split_counters(rows, last, startup),
        start=time.strftime("%H:%M:%S", time.localtime(sample["started"])),
    )
