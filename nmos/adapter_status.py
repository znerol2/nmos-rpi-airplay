"""The adapter's status snapshot, as GET /api/v1/status answers it."""

import time

import clock_policy
from adapter_state import args, ptp, receiver, sender, started, state_lock
from route import route_state
from rx_report import rx_counters
from sender_control import sender_status
from sender_sdp import sender_sdp

CLOCK_FIELDS = ("state", "gmid", "domain", "utc_offset", "traceable", "generation")


def status():
    """One snapshot. The sender's control socket can take up to 2 s, so it is asked first,
    outside the lock. Every field after it comes from one hold of state_lock."""
    reply = sender_status()
    with state_lock:
        clock = ptp["clock"]
        poll = ptp["poll"] or {"offset_ns": None, "port_state": "unknown"}
        return {
            "ptp": dict({k: clock[k] for k in CLOCK_FIELDS}, locked=clock["state"] == "valid"),
            "sender": sender_fields(reply),
            "receiver": receiver_fields(),
            "route": route_state(),
            "ptp_detail": {k: poll[k] for k in ("offset_ns", "port_state")},
            "uptime_s": int(time.time() - started),
        }


def sender_settings(named):
    return {
        "enabled": sender["active"],
        "clock": named,
        "clock_mode": args.clock_mode,
        "dst_ip": sender["dst_ip"],
        "dst_port": sender["dst_port"],
        "channels": 2,
        "ptime_us": args.tx_ptime_us,
        "encoding": "L24",
    }


def sender_report(reply):
    return {
        "active": bool(reply.get("ok") and reply.get("sending")),
        "src_ip": reply.get("src_ip"),
        "src_port": reply.get("src_port"),
        "packets": reply.get("packets_sent", 0),
        "send_errors": reply.get("send_errors"),
        "ratio_ppm": reply.get("ratio_ppm"),
        "utc_offset": reply.get("utc_offset"),
        "clock_generation": reply.get("clock_generation"),
        "ssrc": reply.get("ssrc"),
        "underflow": reply.get("underflow", 0),
        "fifo_ms": reply.get("fifo_ms", 0),
    }


def sender_fields(reply):
    """The adapter's sender settings and what the sender reported. The address and port come
    from the sender's own socket, so they are null while it doesn't answer. enabled is the
    activation the adapter keeps through any stop that the clock mode makes."""
    named = clock_policy.sender_clock(args.clock_mode, ptp["clock"])
    ptp_named = ptp["clock"] if named == "ptp" else None
    sdp = sender_sdp(reply.get("src_ip") or args.iface_ip, ptp_named)
    return {**sender_settings(named), **sender_report(reply), "sdp": sdp}


def receiver_fields():
    fields = ("multicast_ip", "source_ip", "port", "payload_type")
    running = receiver["active"] and receiver["proc"].poll() is None
    return dict(
        {k: receiver[k] for k in fields},
        active=running,
        interface_ip=args.iface_ip,
        **rx_counters(running),
    )
