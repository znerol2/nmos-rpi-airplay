"""The adapter's side of the sender: its control socket, and the PATCH that changes the sender."""

import json
import socket
import time

import adapter_state as st
import clock_policy
from adapter_state import args, ptp, sender, state_lock
from gateway_net import valid_ip, valid_port


def ctl(cmd, timeout=2.0):
    s = socket.socket(socket.AF_UNIX)
    s.settimeout(timeout)
    try:
        s.connect(args.ctl_sock)
        s.sendall((cmd + "\n").encode())
        return json.loads(s.recv(1024).decode())
    finally:
        s.close()


def sender_status():
    try:
        return ctl("status")
    except (OSError, ValueError) as e:
        return {"ok": False, "error": str(e)}


def packets_sent():
    return ctl("status").get("packets_sent", 0)


def wait_packets(advancing, seconds=2.0):
    """Confirm the sender really sends (packets advance) or really stopped (they do not)."""
    first = packets_sent()
    time.sleep(seconds / 2)
    mid = packets_sent()
    time.sleep(seconds / 2)
    last = packets_sent()
    return (last > mid > first) if advancing else (last == mid)


def sender_target(body):
    """The destination a PATCH asks for: (error, settings)."""
    new = dict(sender)
    if "dst_ip" in body:
        if not isinstance(body["dst_ip"], str) or not valid_ip(body["dst_ip"]):
            return f"dst_ip {body['dst_ip']!r} is not a usable IPv4 destination", None
        new["dst_ip"] = body["dst_ip"]
    if "dst_port" in body:
        if not valid_port(body["dst_port"]):
            return f"dst_port {body['dst_port']!r} must be in 1024..65534", None
        new["dst_port"] = body["dst_port"]
    if "src_ip" in body and body["src_ip"] != args.iface_ip:
        error = f"src_ip {body['src_ip']!r} is not the media interface address {args.iface_ip}"
        return error, None
    return None, new


def sender_switch(start, clock):
    """Starts the sender with the published clock, or stops it, and checks the packet counter.
    Returns an error text, or None."""
    r = ctl(f"start {clock['utc_offset']} {clock['generation']}" if start else "stop")
    if not r.get("ok"):
        return "sender refused the command: " + r.get("error", "unknown")
    if wait_packets(start):
        return None
    if start:
        ctl("stop")
        return "the sender did not start sending (packet counter did not advance)"
    return "the sender did not stop (packet counter still advancing)"


def restore_destination(error):
    """The sender may have taken the new destination. The old one goes back, so that the status
    and the SDP name where it sends."""
    try:
        ctl(f"set {sender['dst_ip']} {sender['dst_port']}")
    except (OSError, ValueError) as e:
        error += f"; the old destination did not go back: {e}"
    return error


def change_sender(new, want, clock, switch):
    """Sends the destination and, when switch is set, the start or stop. Returns an error text,
    or None."""
    try:
        reply = ctl(f"set {new['dst_ip']} {new['dst_port']}")
        if not reply.get("ok"):
            return "sender refused the destination: " + reply.get("error", "unknown")
        error = sender_switch(want, clock) if switch else None
    except (OSError, ValueError) as e:
        error = f"sender control socket: {e}"
    return restore_destination(error) if error else None


def patch_sender(body):
    error, new = sender_target(body)
    if error:
        return 400, {"error": error}
    want = bool(body.get("active", sender["active"]))
    with state_lock:
        clock, poll = ptp["clock"], ptp["poll"]
    refusal = clock_policy.start_refusal(args.clock_mode, clock, poll) if want else None
    if refusal:
        return 409, {"error": refusal}
    try:
        error = change_sender(new, want, clock, "active" in body)
    finally:
        # A PATCH changes what the worker's rules read: the activation, and after a failure the
        # sender's own state. The worker runs once the PATCH releases change_lock.
        st.clock_event.set()
    if error:
        return 500, {"error": error}
    with state_lock:
        sender.update(new, active=want)
    reply = sender_status()
    answer = {k: sender[k] for k in ("active", "dst_ip", "dst_port")}
    return 200, dict(answer, src_ip=reply.get("src_ip"), src_port=reply.get("src_port"))
