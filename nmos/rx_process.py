"""The receiver process: starting it, checking that it plays, stopping it, and the PATCH."""

import json
import os
import subprocess
import time

from adapter_state import args, log, pw_account, receiver, stage_path, state_lock
from pipewire_env import as_pw
from route import route_script, script_failure
from rx_launch import rx_launch
from rx_report import rx_log_path, rx_output
from rx_stream import rx_stream


def props_of(o):
    return (o.get("info") or {}).get("props") or {}


def rx_in_graph(pid):
    """True when the graph shows a node named rtp-rx whose PipeWire client is process pid."""
    try:
        dump = as_pw([stage_path("root/usr/bin/pw-dump")])
        objects = json.loads(subprocess.run(dump, capture_output=True, text=True, timeout=6).stdout)
    except (subprocess.TimeoutExpired, ValueError) as e:
        log(f"pw-dump failed: {e}")
        return False
    clients = {
        str(o["id"])
        for o in objects
        if o.get("type") == "PipeWire:Interface:Client"
        and str(props_of(o).get("pipewire.sec.pid")) == str(pid)
    }
    return any(
        o.get("type") == "PipeWire:Interface:Node"
        and props_of(o).get("node.name") == "rtp-rx"
        and str(props_of(o).get("client.id")) in clients
        for o in objects
    )


def rx_kill(proc):
    """Stops a receiver: SIGTERM, and SIGKILL after 2 s."""
    proc.terminate()
    try:
        proc.wait(timeout=2)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


def rx_stop():
    """Stops the running receiver, if there is one, and marks the receiver inactive."""
    with state_lock:
        proc = receiver["proc"]
        receiver.update(active=False, proc=None)
    if proc:
        rx_kill(proc)


def rx_spawn(launch):
    """Writes the receiver's configuration file and starts it. Returns the process and where
    its output begins in rx.log."""
    conf, text = launch["conf"]
    os.makedirs(os.path.dirname(conf), exist_ok=True)
    with open(conf, "w") as f:
        f.write(text)
    os.chown(conf, pw_account().pw_uid, pw_account().pw_gid)
    with open(rx_log_path(), "ab") as out:
        log_from = out.seek(0, os.SEEK_END)
        return subprocess.Popen(launch["argv"], stdout=out, stderr=out), log_from


def rx_wait_ready(proc):
    """None once a new receiver plays: its process runs, the graph shows its rtp-rx node, and
    the route script has linked that node. Otherwise the reason it doesn't. Packets don't count,
    because a controller may connect a receiver before its sender starts."""
    deadline = time.monotonic() + 5
    while proc.poll() is None and not rx_in_graph(proc.pid):
        if time.monotonic() > deadline:
            return "the receiver's rtp-rx node did not appear in the audio graph within 5 s"
        time.sleep(0.5)
    if proc.poll() is not None:
        return f"the receiver exited with status {proc.returncode}"
    # The new node has no links yet. Apply the current route again, so route rx plays it.
    p = route_script("reapply")
    if p.returncode != 0:
        return f"the route script did not link the receiver: {script_failure(p)}"
    return None


def rx_start(launch):
    """Starts a receiver and waits until it plays. On failure it stops it again and returns why,
    with the end of the receiver's own output."""
    proc, log_from = rx_spawn(launch)
    error = rx_wait_ready(proc)
    if error:
        rx_kill(proc)
        output = rx_output(log_from).strip()[-300:]
        return f"{error}; its output: {output}" if output else error
    with state_lock:
        receiver.update(launch["stream"], active=True, proc=proc, launch=launch, log_from=log_from)
    return None


def rx_answer():
    fields = ("active", "multicast_ip", "source_ip", "port")
    return dict({k: receiver[k] for k in fields}, interface_ip=args.iface_ip)


def replace_receiver(launch):
    """Starts the new receiver in place of the running one. When it fails, the old one starts
    again with its old launch. Returns an error text, or None."""
    previous = receiver["launch"] if receiver["active"] else None
    rx_stop()
    error = rx_start(launch)
    if error and previous:
        again = rx_start(previous)
        if again:
            error += f"; the previous receiver did not start again either: {again}"
    return error


def patch_receiver(body):
    """The two receivers never run at once, because both would be named rtp-rx. So the new one
    replaces the old one."""
    if not body.get("active"):
        rx_stop()
        return 200, rx_answer()
    error, stream = rx_stream(body)
    if error:
        return 400, {"error": error}
    error, launch = rx_launch(stream)
    error = error or replace_receiver(launch)
    if error:
        return 500, {"error": error}
    log(
        f"receiver: {stream['multicast_ip']}:{stream['port']} from "
        f"{stream['source_ip'] or 'any sender'}, payload type {stream['payload_type']}, "
        f"packet time {stream['ptime_ms']:g} ms, engine {launch['engine']}"
    )
    return 200, rx_answer()
