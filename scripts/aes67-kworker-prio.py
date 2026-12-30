#!/usr/bin/python3
"""Gives the unbound kernel workers (kworker/u*) a real-time priority. Runs from
aes67-kworker-prio.service, which grants it CAP_SYS_NICE.
Usage: aes67-kworker-prio.py [PRIORITY]
The default priority is 55. Stop the service to end it. The argument "off" sets every worker
back to the normal class and exits.

Why: the kernel copies each multicast packet onto the receiver's macvlan in a work item that a
normal-priority kworker/u* runs. The real-time AirPlay and sender threads outrank it, so at an
AirPlay connect the packets reach rtp_rx in bursts and its buffer runs low.

How: the pool starts new workers on demand, each in the normal class, so this program checks
/proc every 50 ms and sets the class of each new worker once.
"""
import os
import sys
import time

ARG = sys.argv[1] if len(sys.argv) > 1 else "55"
OFF = ARG == "off"
PRIO = 0 if OFF else int(ARG)
PREFIX = "kworker/u"


def comm(pid):
    try:
        with open(f"/proc/{pid}/comm") as f:
            return f.read().strip()
    except OSError:
        return ""


def apply(pid):
    try:
        if OFF:
            os.sched_setscheduler(pid, os.SCHED_OTHER, os.sched_param(0))
        else:
            os.sched_setscheduler(pid, os.SCHED_FIFO, os.sched_param(PRIO))
        return True
    except OSError:
        return False


class Workers:
    """The unbound kernel workers seen so far, their pools and the ones already set.

    A worker is named kworker/uPOOL:N. The pool that serves the system unbound queue
    (macvlan_process_broadcast) shows events_unbound in a worker's name at some time. The Wi-Fi
    (brcmf_wq) and Bluetooth (hci0) workers live in other pools and stay in the normal class. The
    pool number is not fixed between boots, so the program learns it from the worker names."""

    def __init__(self):
        self.seen, self.tracked, self.done, self.learned = set(), {}, set(), set()

    def scan(self, pids):
        for pid in pids - self.seen:
            name = comm(pid)
            if name.startswith(PREFIX):
                self.tracked[pid] = name.split(":")[0]
        self.seen = pids

    def learn(self, pids):
        for pid in list(self.tracked):
            if pid not in pids:
                del self.tracked[pid]
                self.done.discard(pid)
            elif "events_unbound" in comm(pid):
                self.learned.add(self.tracked[pid])

    def apply_new(self, pids):
        new = [
            pid
            for pid, pool in self.tracked.items()
            if pool in self.learned and pid not in self.done and pid in pids
        ]
        applied = [pid for pid in new if apply(pid)]
        self.done.update(applied)
        return applied

    def report(self, applied):
        mode = "normal class" if OFF else f"FIFO {PRIO}"
        pools = sorted(self.learned)
        print(f"{mode} for kworker pids {sorted(applied)} (pools {pools})", flush=True)


def main():
    workers = Workers()
    tick = 0
    while True:
        pids = {int(x) for x in os.listdir("/proc") if x.isdigit()}
        workers.scan(pids)
        if OFF:
            workers.learned = set(workers.tracked.values())
        elif tick % 20 == 0:
            workers.learn(pids)
        applied = workers.apply_new(pids)
        if applied:
            workers.report(applied)
        if OFF:
            return
        tick += 1
        time.sleep(0.05)


main()
