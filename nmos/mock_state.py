"""The mock adapter's settings and the one state record that its modules change."""

import argparse
import ipaddress
import threading
import time

args = argparse.Namespace()
lock = threading.Lock()
state = {}
started = time.time()
# A documentation MAC address for the localmac form of the SDP.
SRC_MAC = "00-00-5E-00-53-21"


def configure(parsed):
    vars(args).update(vars(parsed))
    state.update(initial_state())


def initial_state():
    return {
        "ptp": {
            "state": "valid",
            "locked": True,
            "gmid": args.gmid,
            "domain": args.domain,
            "utc_offset": 37,
            "traceable": False,
            "generation": 1,
        },
        "ptp_detail": {"offset_ns": 0, "port_state": "SLAVE"},
        "sender": initial_sender(),
        "receiver": initial_receiver(),
        "route": {"desired": "ap", "applied": "ap"},
        "fail": {"sender": None, "receiver": None, "route": None},
        "slow": {},
    }


def initial_sender():
    return {
        "enabled": False,
        "active": False,
        "clock": "ptp",
        "clock_mode": "strict",
        "dst_ip": "239.69.150.243",
        "dst_port": 5004,
        "src_ip": args.iface_ip,
        # A bound socket's port, which differs from the destination port.
        "src_port": 49152,
        "channels": 2,
        "ptime_us": 1000,
        "encoding": "L24",
        "packets": 0,
        "send_errors": 0,
        "ratio_ppm": 0.0,
        "utc_offset": None,
        "clock_generation": None,
        "ssrc": 4660,
        "underflow": 0,
        "fifo_ms": 0,
    }


def initial_receiver():
    return {
        "active": False,
        "multicast_ip": "",
        "source_ip": "",
        "interface_ip": args.iface_ip,
        "port": 5004,
        "payload_type": None,
        "packets": 0,
        "lost": 0,
        "src_drop": 0,
        "pt_drop": 0,
        "ssrc_change": 0,
        "under": 0,
        "corr_ppm": 0,
    }


def valid_ip(v, multicast_ok=True):
    try:
        ip = ipaddress.IPv4Address(v)
    except ValueError:
        return False
    if str(ip) != v or ip.is_unspecified or ip.is_reserved:
        return False
    return multicast_ok or not ip.is_multicast
