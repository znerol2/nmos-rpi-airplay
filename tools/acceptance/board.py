"""Runs commands on the board over ssh and reads its processes."""

import subprocess
import time
from collections import namedtuple

PW_LOG = "/run/aes67-gateway/work/gateway/pw.log"
XRUN_COMMAND = f"[ -r {PW_LOG} ] && grep -c 'XRun!' {PW_LOG}; true"
Run = namedtuple("Run", "rc out err")
Proc = namedtuple("Proc", "pid start args")


class EvidenceError(Exception):
    """A command or read that the run needs did not work."""


def run_command(argv, stdin=None, timeout=60):
    try:
        done = subprocess.run(argv, input=stdin, capture_output=True, text=True, timeout=timeout)
    except (subprocess.TimeoutExpired, OSError) as error:
        return Run(-1, "", f"{type(error).__name__}: {error}")
    return Run(done.returncode, done.stdout, done.stderr)


def ssh(host, command, stdin=None, timeout=60):
    options = ["-o", "ConnectTimeout=8", "-o", "BatchMode=yes"]
    return run_command(["ssh", *options, host, command], stdin, timeout)


def must(run, what):
    """Returns the output of a command that has to work."""
    if run.rc != 0:
        raise EvidenceError(f"{what} failed (exit {run.rc}): {run.err.strip()[:100]}")
    return run.out


def proc_command(name):
    """Prints pid, start time and command line of the oldest process with this name."""
    return (
        f'p=$(pgrep -o -x {name}); [ -n "$p" ] && '
        f"echo \"$p $(awk '{{print $22}}' /proc/$p/stat) $(ps -o args= -p $p)\"; true"
    )


def parse_proc(text):
    parts = text.split(None, 2)
    if len(parts) < 3 or not (parts[0].isdigit() and parts[1].isdigit()):
        return None
    return Proc(parts[0], parts[1], parts[2].strip())


def same_process(first, second):
    return first is not None and second is not None and first[:2] == second[:2]


def new_process(ssh, name, before, seconds=30):
    """Reads the process with this name until it is not the one from before the restart, for up
    to `seconds`: a service can start it a little after systemctl or IS-05 returns."""
    deadline = time.monotonic() + seconds
    while True:
        run = ssh(proc_command(name))
        proc = parse_proc(run.out)
        if (proc and not same_process(proc, before)) or time.monotonic() > deadline:
            return run
        time.sleep(1)


def parse_int(text):
    try:
        return int(text.strip())
    except ValueError:
        return None
