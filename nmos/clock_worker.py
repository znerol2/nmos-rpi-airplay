"""Two threads that follow the PTP clock: one polls ptp4l, the other steers the sender by it."""

import subprocess
import time

import adapter_state as st
import clock_policy
import ptp_clock
from adapter_state import args, change_lock, log, ptp, sender, stage_path, state_lock
from sender_control import sender_status, sender_switch

PMC_REQUESTS = (
    "GET PORT_DATA_SET",
    "GET PARENT_DATA_SET",
    "GET TIME_STATUS_NP",
    "GET TIME_PROPERTIES_DATA_SET",
    "GET GRANDMASTER_SETTINGS_NP",
)

# Why the sender is not where the clock mode wants it, or None. While it is set, the poll wakes the
# worker once a second, because nothing else would until the clock changes.
clock_fault = None


def pmc_dump():
    command = [stage_path("root/usr/sbin/pmc"), "-u", "-b", "0", "-d", str(args.domain)]
    command += ["-s", stage_path("ptp", "ptp4l.ro.sock")]
    command += ["-i", stage_path("ptp", "pmc-adapter.sock")]
    result = subprocess.run(command + list(PMC_REQUESTS), capture_output=True, text=True, timeout=4)
    return result.stdout


def read_poll():
    try:
        return ptp_clock.parse_pmc(pmc_dump())
    except (OSError, subprocess.TimeoutExpired):
        return None


def step_clock(poll):
    """Steps the clock with a poll. Returns the clock and poll before, and the clock after."""
    with state_lock:
        before, last = ptp["clock"], ptp["poll"]
        now = time.monotonic()
        ptp["clock"] = ptp_clock.next_clock(before, poll, now, args.lock_ns, args.holdover_s)
        ptp["poll"] = poll
        return before, last, ptp["clock"]


def clock_view(clock, poll):
    """What the worker's rules read from a clock and a poll."""
    return (clock["state"], clock["generation"], clock_policy.pulling(clock, poll))


def poll_ptp():
    """Polls ptp4l about once a second and steps the clock. pmc runs outside the lock."""
    while True:
        poll = read_poll()
        before, last, after = step_clock(poll)
        if after["state"] != before["state"]:
            log(f"ptp: {before['state']} -> {after['state']}, poll {poll}")
        if clock_view(after, poll) != clock_view(before, last) or clock_fault:
            st.clock_event.set()
        time.sleep(1.0)


def follow_clock():
    """The clock worker: after each wake-up, it sends the one command that the clock mode asks
    for. It holds change_lock, so its commands never interleave with a PATCH. A fault is logged
    when it changes, and when it clears."""
    global clock_fault
    while True:
        st.clock_event.wait()
        st.clock_event.clear()
        with change_lock:
            fault = follow_once()
        if fault != clock_fault:
            log(f"clock worker: {fault or 'the sender follows the clock again'}")
        clock_fault = fault


def run_command(command, clock):
    """Carries out start, stop or restart. Returns an error text, or None."""
    try:
        error = sender_switch(False, clock) if command != "start" else None
        if command != "stop" and not error:
            error = sender_switch(True, clock)
    except (OSError, ValueError) as e:
        error = f"sender control socket: {e}"
    return error


def follow_once():
    """Asks the sender for its state, and sends what the clock mode asks for, if anything.
    Returns why the sender is not where the clock mode wants it, or None."""
    reply = sender_status()
    with state_lock:
        clock, poll, enabled = ptp["clock"], ptp["poll"], sender["active"]
    if enabled and not reply.get("ok"):
        return f"the sender does not answer: {reply.get('error', 'unknown')}"
    running = reply if reply.get("ok") else None
    command = clock_policy.next_command(args.clock_mode, clock, poll, enabled, running)
    if not command:
        return None
    if not clock_fault:
        # While a command keeps failing, the fault line already says what fails and when it clears.
        log(f"clock {clock['state']}, generation {clock['generation']}: sender {command}")
    error = run_command(command, clock)
    return f"sender {command} failed: {error}" if error else None
