"""The command-line options of the adapter."""

import argparse

import ptp_clock


def add_network_options(ap):
    ap.add_argument("--port", type=int, default=8090)
    ap.add_argument("--bind", default="127.0.0.1")
    ap.add_argument("--iface-ip", required=True)
    ap.add_argument("--stage", default="/run/aes67-gateway")
    ap.add_argument("--name", default="AirPlay AES67 gateway")


def add_clock_options(ap):
    ap.add_argument("--domain", type=int, default=127)
    ap.add_argument(
        "--lock-ns",
        type=int,
        default=250000,
        help="largest |master_offset| that still counts as locked",
    )
    ap.add_argument(
        "--holdover-s",
        type=float,
        default=ptp_clock.HOLDOVER_S,
        help="seconds of holdover before the clock counts as invalid",
    )
    ap.add_argument(
        "--clock-mode",
        choices=("strict", "fallback"),
        default="strict",
        help="what the sender does once the clock is invalid: strict stops it until the clock "
        "is valid again; fallback keeps it sending on its own clock, and the SDP says so",
    )


def add_sender_options(ap):
    ap.add_argument(
        "--group",
        default="",
        help="sender multicast group; default 239.<3rd>.<4th octet of --iface-ip>.1 "
        "(3rd octet = VLAN ID, flow 1)",
    )
    ap.add_argument("--ctl-sock", default="/run/aes67-gateway/run/sender.ctl")
    ap.add_argument(
        "--src-mac",
        default="",
        help="MAC address of the sender interface, for the ts-refclk:localmac form used while "
        "PTP is not locked (ST 2110-10 section 8.2), for example 00:00:5e:00:53:21",
    )
    ap.add_argument(
        "--tx-ptime-us",
        type=int,
        choices=(1000, 250, 125),
        default=1000,
        help="packet time the sender sends, in microseconds. Must equal the sender's "
        "--ptime-us (the runner passes both from settings.json)",
    )


def add_receiver_options(ap):
    ap.add_argument("--rx-latency-ms", type=int, default=100)
    ap.add_argument(
        "--rx-engine",
        choices=("stock", "c"),
        default="stock",
        help="receiver: stock = PipeWire's rtp-source module (default); c = rtp_rx, a C "
        "receiver that reads packets in batches. The file <stage>/run/rx-engine, when it holds "
        "'stock' or 'c', overrides this at each activation, so the engine can change without "
        "a restart",
    )
    ap.add_argument(
        "--rx-bin", default=None, help="path of rtp_rx for --rx-engine c (default <stage>/rtp_rx)"
    )
    ap.add_argument(
        "--quantum", type=int, default=480, help="the graph cycle in frames, passed to rtp_rx"
    )
    ap.add_argument("--pw-instance", default="gateway-audio")
    ap.add_argument("--pw-user", default="gateway")


def parse_args(argv=None):
    ap = argparse.ArgumentParser()
    add_network_options(ap)
    add_clock_options(ap)
    add_sender_options(ap)
    add_receiver_options(ap)
    return ap.parse_args(argv)
