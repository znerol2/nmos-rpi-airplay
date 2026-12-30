"""The verdict of one receiver run: the evidence it needs and the limits it keeps."""

import board
from acceptance import Verdict
from receiver_packets import check_rtp
from receiver_rows import current_rows, effective_target_us, option, summarize


def check_process(v, sample):
    before, after, end = sample["before"], sample["after"], sample["end"]
    v.need(after is not None, "no rtp_rx process after the restart")
    v.need(
        not board.same_process(after, before),
        "rtp_rx has the pid and start time it had before",
    )
    v.need(board.same_process(after, end), "rtp_rx restarted in the window")
    restart = sample["runs"]["restart"]
    v.need(
        restart.out.startswith("OK"),
        f"the receiver restart did not report OK: {restart.out.strip()[:80]}",
    )


def check_log(v, sample):
    """The rows cover the whole window and belong to the new process."""
    v.need(sample["log_start"] is not None and sample["log_end"] is not None, "log size not read")
    rotated = (sample["log_end"] or 0) < (sample["log_start"] or 0)
    v.need(
        not rotated,
        f"rx.log was rotated or emptied during the run "
        f"({sample['log_start']} to {sample['log_end']} bytes)",
    )
    rows = current_rows(sample["rows"])
    v.need(long_enough(v, sample["secs"]), f"{sample['secs']} s leave no steady window")
    if not v.need(rows, "no counter rows from the new receiver"):
        return
    v.need(
        rows[0]["t"] <= 2, f"the first row of the new receiver is t={rows[0]['t']:g}, not its start"
    )
    v.window(len(rows), sample["secs"], "counter rows")
    v.covered([r["t"] for r in rows], 0, sample["secs"], "counter rows")
    check_rtp(v, sample, rows)


def long_enough(v, secs):
    return secs >= v.lim("startup_seconds") + v.lim("steady_min_seconds")


def check_stream(v, sample):
    """The receiver listens to the stream the scenario needs."""
    args = sample["after"].args if sample["after"] else ""
    for name in ("group", "port"):
        wanted = sample["expect"][name]
        v.need(wanted, f"set EXPECT_{name.upper()} to the stream the receiver must use")
        v.need(
            not wanted or option(args, name) == wanted,
            f"receiver {name} is {option(args, name)}, expected {wanted}",
        )
    source = sample["expect"]["source"]
    v.need(
        not source or option(args, "source") == source,
        f"receiver source is {option(args, 'source')}, expected {source}",
    )
    if sample["target_us"]:
        v.need(
            effective_target_us(args) == sample["target_us"],
            f"the override {sample['target_us']} us is not in the receiver command line",
        )


def check_sink_counter(v, sample):
    start, end = sample["xr_start"], sample["xr_end"]
    v.need(start is not None and end is not None, "sink xrun counter not readable (pw.log)")
    v.need(
        start is None or end is None or end >= start, f"pw.log counter went down ({start} to {end})"
    )


def check_evidence(v, sample):
    v.all_ran(sample["runs"])
    check_process(v, sample)
    check_log(v, sample)
    check_stream(v, sample)
    check_sink_counter(v, sample)


def check_counters(v, out):
    """The receiver counters that every test shares, after the start-up seconds."""
    startup = v.lim("startup_seconds")
    for name in ("under", "lost", "resync"):
        got, limit = out[f"{name}_after15"], v.lim(f"max_{name}")
        v.meet(got <= limit, f"{name} {got} after the first {startup} s, limit {limit}")
    v.meet(out["sink_xruns"] <= v.lim("max_sink_xruns"), f"{out['sink_xruns']} sink xruns")


def check_idle(v, out):
    """What the idle receiver tests add: no late packets or slips, a steady graph cycle and a
    filled buffer."""
    for name in ("late", "slip"):
        got, limit = out[f"{name}_after15"], v.lim(f"max_{name}")
        v.meet(
            got <= limit,
            f"{name} {got} after the first {v.lim('startup_seconds')} s, limit {limit}",
        )
    v.meet(out["cyc_max_ms"] <= v.lim("cycle_max_ms"), f"graph cycle max {out['cyc_max_ms']} ms")
    v.meet(out["pre_min_ms"] >= v.lim("prebuffer_min_ms"), f"pre-buffer min {out['pre_min_ms']} ms")


def judge(sample, v=None):
    v = v or Verdict()
    check_evidence(v, sample)
    if not v.invalid:
        out = summarize(sample, v.lim("startup_seconds"))
        check_counters(v, out)
        check_idle(v, out)
    return v
