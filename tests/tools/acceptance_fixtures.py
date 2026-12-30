"""Collected samples and command results for the acceptance tools.

The builders return a clean run that passes. A test changes one thing and checks the verdict.
The tools run against boards, so these fixtures stand in for what the tools collect.
"""

import os

from helpers import REPO

from board import Proc, Run

TOOLS = os.path.join(REPO, "tools", "acceptance")

GROUP = "239.2.21.1"
PORT = "5004"
RX_ARGS = (
    f"/run/aes67-gateway/rtp_rx --iface ptpmv0 --group {GROUP} --port {PORT} --ptime-us 125 "
    "--wake-us 1000 --fifo 83 --pw-node rtp-rx --target-ms 15"
)


def ok_run(out=""):
    return Run(0, out, "")


def failed_run():
    return Run(255, "", "ssh: connect to host 192.0.2.1 port 22: Operation timed out")


def rx_log(
    seconds, pps=8000, first_t=1, cycle_max=None, pre_min=None, dropped=0.0, silent=(), **counters
):
    """The text rtp_rx writes: two lines per second. A counter is a number or {t: value} steps.
    cycle_max and pre_min are {t: ms} for the seconds that differ from 10.7 and 13.9. dropped is
    the share of the packets that came from another sender, and no packet arrives in the seconds
    listed in silent."""
    cycle_max, pre_min = cycle_max or {}, pre_min or {}

    def value(name, t):
        steps = counters.get(name, 0)
        if not isinstance(steps, dict):
            return steps
        reached = [v for start, v in sorted(steps.items()) if start <= t]
        return reached[-1] if reached else 0

    lines = []
    for t in range(first_t, first_t + seconds):
        packets = pps * sum(1 for second in range(1, t) if second + 1 not in silent)
        lines.append(
            f"t={t} pkts={packets} lost={value('lost', t)} reorder=0 late={value('late', t)} dup=0 "
            f"bad=0 src_drop={int(packets * dropped)} pt_drop=0 ssrc_change=0 wakes/s={pps} "
            "batch_max=2 late>500us=0 cpu=12.5% svc_max_us=1100"
        )
        lines.append(
            f"   pw fill_ms=15.0 fill_min_ms=14.2 fill_max_ms=16.1 corr_ppm=0 "
            f"under={value('under', t)} "
            f"slip={value('slip', t)} slip_max_frames=0 over=0 resync={value('resync', t)} "
            f"cyc_min_ms=9.20 cyc_max_ms={cycle_max.get(t, 10.7)} "
            f"pre_min_ms={pre_min.get(t, 13.9)} pre_max_ms=16.1"
        )
    return "\n".join(lines) + "\n"


def floor_sample(rows_text=None, **changes):
    import buffer_floor

    sample = dict(
        label="test",
        secs=300,
        target_us=0,
        runs={
            name: ok_run()
            for name in ("before", "restart", "after", "age", "slice", "log_start", "log_end")
        },
        before=Proc("100", "5000", RX_ARGS),
        after=Proc("250", "9000", RX_ARGS),
        end=Proc("250", "9000", RX_ARGS),
        log_start=1000,
        log_end=60000,
        rows=buffer_floor.parse(rows_text or rx_log(300)),
        xr_start=0,
        xr_end=0,
        expect=dict(group=GROUP, port=PORT, source=None),
        started=1000.0,
    )
    sample["runs"]["restart"] = ok_run("OK restarted\n")
    sample["runs"]["xr_start"] = ok_run("0\n")
    sample["runs"]["xr_end"] = ok_run("0\n")
    sample.update(changes)
    return sample


def reading(t, packets, **changes):
    """One counter reading of the receiver, as connect_cycles.py takes it. The receiver started 40 s
    before the Mac's clock read 0."""
    data = dict(
        run=ok_run(),
        t=t,
        rx_t=t + 40.0,
        off=1000 + int(t),
        xr=0,
        temp=55.0,
        under=0,
        slip=0,
        resync=0,
        lost=0,
        late=0,
        over=0,
        accepted=packets,
        proc=Proc("250", "9000", RX_ARGS),
    )
    data.update(changes)
    return data


def cycle(index=1, **changes):
    data = dict(
        cycle=index,
        A=reading(100.0, 1_000_000),
        B=reading(150.0, 1_400_000),
        C=reading(170.0, 1_560_000),
        runs=dict(
            throttled=ok_run("throttled=0x0\n"),
            session_a=ok_run(),
            session_b=ok_run(),
            session_c=ok_run(),
        ),
        connect=Run(1, "", "Output device not found"),  # an error, and the session still opened
        disconnect=ok_run(),
        session_a="",
        session_b="192.0.2.50:7000",
        session_c="",
        expect=dict(group=GROUP, port=PORT, source=None),
    )
    data.update(changes)
    return data


def ptp_log(lock_after=38.0, post=180, rate=8, start=5000.0, locked=True):
    """The ptp4l log of one start: the start line, a few lines before the lock, then offsets."""
    lines = [f"ptp4l[{start:.3f}]: port 1 (ptpmv0): INITIALIZING to LISTENING on INIT_COMPLETE"]
    lock = start + lock_after
    if locked:
        lines.append(f"ptp4l[{lock - 1:.3f}]: master offset 900 s1 freq -100 path delay 400")
        for i in range(post * rate + 4):
            offset = 200 * (-1) ** i + i % 40
            lines.append(f"ptp4l[{lock + i / rate:.3f}]: master offset {offset} s2 freq -50 path")
    return "\n".join(lines) + "\n"


def restart_sample(log=None, **changes):
    data = dict(
        runs={name: ok_run() for name in ("uptime", "before", "restart", "new", "log", "end")},
        uptime=4990.0,
        before=Proc("700", "400", "ptp4l"),
        new=Proc("900", "499500", "ptp4l"),
        end=Proc("900", "499500", "ptp4l"),
        log=log if log is not None else ptp_log(),
    )
    data.update(changes)
    return data


def load(**changes):
    data = dict(
        runs=dict(
            bigfile=ok_run("5000000\n"),
            loadavg=ok_run("3.9 3.1 1.2 5/200 123\n"),
            loops=ok_run("4\n"),
        ),
        bigfile=5_000_000,
        load1=3.9,
        loops=4,
        codes=[None, None, None, None],
        work=[40, 38, 300, None],
        left=0,
    )
    data.update(changes)
    return data
