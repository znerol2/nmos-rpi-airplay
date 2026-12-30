"""The adapter's settings, locks and the records that its modules share."""

import argparse
import functools
import os
import pwd
import threading
import time

import ptp_clock

# Filled by configure() from the command line, before any other module reads it.
args = argparse.Namespace()

state_lock = threading.Lock()
change_lock = threading.Lock()
# Wakes the clock worker: set when the clock changes, after each sender PATCH, and at each poll
# while the worker reports a fault.
clock_event = threading.Event()
started = time.time()

# launch is what starts the running receiver again: its command with the environment, and the
# configuration file it reads. log_from is where its output begins in rx.log.
receiver = {
    "active": False,
    "multicast_ip": "",
    "source_ip": "",
    "port": 5004,
    "payload_type": None,
    "proc": None,
    "launch": None,
    "log_from": 0,
}
sender = {"active": False, "dst_port": 5004}
ptp = {"poll": None}


def configure(parsed):
    vars(args).update(vars(parsed))
    pw_account()
    sender["dst_ip"] = args.group or "239.%s.1" % ".".join(args.iface_ip.split(".")[2:])
    ptp["clock"] = ptp_clock.new_clock(args.domain)


def stage_path(*parts):
    return os.path.join(args.stage, *parts)


@functools.cache
def pw_account():
    """The unprivileged user that runs PipeWire and the receivers."""
    return pwd.getpwnam(args.pw_user)


def log(msg):
    print(time.strftime("%H:%M:%S"), msg, flush=True)
