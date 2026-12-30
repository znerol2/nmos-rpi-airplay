"""The load generators of the stress tool: ssh pulls and logins from this computer, and busy
loops on the gateway. Starts and stops them, and checks that the load really ran."""

import contextlib
import os
import re
import shlex
import signal
import subprocess
import tempfile

import board
from stress_pi import host, ssh

BIGFILE = "/tmp/bigfile"
BIGFILE_BYTES = 5_000_000

# Each ssh generator adds a line to its count file {done} for every command that worked, so that
# a loop of failing logins doesn't count as load.
PULL = (
    f"while :; do ssh -o ConnectTimeout=8 {{host}} 'cat {BIGFILE}' > /dev/null 2>&1 "
    "&& echo >> {done}; done"
)
LOGIN = (
    "while :; do ssh -o ConnectTimeout=8 {host} true > /dev/null 2>&1 && echo >> {done}; "
    "sleep 0.5; done"
)
HOG = "ssh -o ConnectTimeout=8 {host} {hog} > /dev/null 2>&1"
LOADS = {
    "heavy-pull": [PULL] * 4,
    "heavy-login": [LOGIN] * 2,
    "cpu-hog": [HOG],
    "mix": [PULL] * 2 + [LOGIN, HOG],
}
# Each busy loop on the Pi runs as "sh -c BUSY_LOOP <marker>". A pattern for that whole command
# line counts the loops of one run, and never the shells that start them or run pgrep.
BUSY_LOOP = "while :; do :; done"
HOG_WORKERS = 4


def hog_command(limit, marker):
    """The busy loops, for the Pi's shell. Each ends by itself after `limit` s, in case this
    computer goes away."""
    loop = f"timeout {limit} sh -c {shlex.quote(BUSY_LOOP)} {marker}"
    return f"for i in $(seq {HOG_WORKERS}); do {loop} & done; wait"


def busy_loops(marker):
    """A pgrep -f pattern for the busy loops of one run, quoted for the Pi's shell."""
    return shlex.quote(f"^sh -c {BUSY_LOOP} {marker}$")


def start_load(mode, limit):
    """Starts the generators of the mode, each in its own process group, and gives each ssh
    generator a count file. The name of the run's folder marks its busy loops."""
    folder = tempfile.mkdtemp(prefix="aes67-load-")
    marker = os.path.basename(folder)
    hog = shlex.quote(hog_command(limit, marker))
    started = dict(procs=[], done=[], marker=marker)
    for i, template in enumerate(LOADS[mode]):
        done = os.path.join(folder, f"{i}.count") if "{done}" in template else None
        command = template.format(host=shlex.quote(host()), hog=hog, done=done)
        started["procs"].append(subprocess.Popen(["sh", "-c", command], start_new_session=True))
        started["done"].append(done)
    return started


def stop_load(started):
    """Stops the generators this run started and their busy loops on the Pi. Returns how many
    processes of this run are left on the Pi, or None when that can't be read."""
    for p in started["procs"]:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(p.pid, signal.SIGTERM)
    for p in started["procs"]:
        with contextlib.suppress(subprocess.TimeoutExpired):
            p.wait(timeout=5)
    loops = busy_loops(started["marker"])
    left = ssh(f"pkill -f {loops}; sleep 1; pgrep -c -f {loops} || true")
    return board.parse_int(left.out) if left.rc == 0 else None


def count_lines(path):
    """The commands that worked, from a count file, or None for a generator without one."""
    if path is None:
        return None
    try:
        with open(path) as f:
            return sum(1 for _ in f)
    except FileNotFoundError:
        return 0


def read_load(started):
    """The load just before it stops: the generators and their work, the pull file, and the busy
    loops and load average on the Pi."""
    runs = dict(
        bigfile=ssh(f"stat -c %s {BIGFILE}"),
        loadavg=ssh("cat /proc/loadavg"),
        loops=ssh(f"pgrep -c -f {busy_loops(started['marker'])} || true"),
    )
    first = runs["loadavg"].out.split()[:1]
    load1 = float(first[0]) if first and re.fullmatch(r"[\d.]+", first[0]) else None
    return dict(
        runs=runs,
        bigfile=board.parse_int(runs["bigfile"].out),
        load1=load1,
        loops=board.parse_int(runs["loops"].out),
        codes=[p.poll() for p in started["procs"]],
        work=[count_lines(path) for path in started["done"]],
    )


def check_load(v, load, mode):
    """The load mix of the scenario ran: every generator still runs and did its work, the load
    reached the Pi, and none of it was left there afterwards."""
    v.all_ran(load["runs"], "load ")
    codes, work, wanted = load["codes"], load["work"], len(LOADS[mode])
    v.need(
        len(codes) == wanted and all(code is None for code in codes),
        f"{wanted} load generators should still run, found exit codes {codes}",
    )
    v.need(0 not in work, f"an ssh load generator had no command that worked: counts {work}")
    if mode in ("heavy-pull", "mix"):
        v.need(load["bigfile"] == BIGFILE_BYTES, f"{BIGFILE} has {load['bigfile']} bytes")
    if mode in ("cpu-hog", "mix"):
        v.need(
            load["loops"] == HOG_WORKERS,
            f"{load['loops']} busy loops of this run on the Pi, expected {HOG_WORKERS}",
        )
        wanted = v.lim("load_min")
        v.need(
            load["load1"] is not None and load["load1"] >= wanted,
            f"load average {load['load1']}, expected {wanted} or more",
        )
    v.need(load.get("left") == 0, f"{load.get('left')} load processes of this run left on the Pi")
