"""A small network of namespaces for the firewall tests, and the probes that use it.

The gateway has wlan0 and eth0, each one end of a veth pair. The other ends sit in namespaces
that play a phone on the access point and a computer on the Ethernet network. Each probe starts a
listener in the target's namespace and sends from the source's, so a packet either arrives or
doesn't. The rules come from the role's template, rendered with the page's two choices.
"""

import os
import subprocess
import time

import jinja2

from helpers import REPO

TEMPLATE = os.path.join(REPO, "ansible/roles/access-point/templates/firewall.nft.j2")
GATEWAY, PHONE, LAN = "fwt-gateway", "fwt-phone", "fwt-lan"
NAMESPACES = (GATEWAY, PHONE, LAN)
# The phone is 10.42.0.2 behind wlan0. The computer is 192.0.2.1 on eth0, and also answers as
# 10.0.0.1 and, in IPv6, as 2001:db8:1::1.
LINKS = (
    f"ip -n {GATEWAY} link add wlan0 type veth peer name phone0 netns {PHONE}",
    f"ip -n {GATEWAY} link add eth0 type veth peer name lan0 netns {LAN}",
    f"ip -n {GATEWAY} addr add 10.42.0.1/24 dev wlan0",
    f"ip -n {GATEWAY} addr add 2001:db8:42::1/64 dev wlan0 nodad",
    f"ip -n {GATEWAY} addr add 192.0.2.254/24 dev eth0",
    f"ip -n {GATEWAY} addr add 2001:db8:1::254/64 dev eth0 nodad",
    f"ip -n {PHONE} addr add 10.42.0.2/24 dev phone0",
    f"ip -n {PHONE} addr add 2001:db8:42::2/64 dev phone0 nodad",
    f"ip -n {LAN} addr add 192.0.2.1/24 dev lan0",
    f"ip -n {LAN} addr add 10.0.0.1/32 dev lo",
    f"ip -n {LAN} addr add 2001:db8:1::1/64 dev lan0 nodad",
    *(f"ip -n {GATEWAY} link set {name} up" for name in ("lo", "wlan0", "eth0")),
    *(f"ip -n {PHONE} link set {name} up" for name in ("lo", "phone0")),
    *(f"ip -n {LAN} link set {name} up" for name in ("lo", "lan0")),
    f"ip -n {GATEWAY} route add 10.0.0.1/32 via 192.0.2.1",
    f"ip -n {PHONE} route add default via 10.42.0.1",
    f"ip -6 -n {PHONE} route add default via 2001:db8:42::1",
    f"ip -n {LAN} route add default via 192.0.2.254",
    f"ip -6 -n {LAN} route add default via 2001:db8:1::254",
    f"ip netns exec {GATEWAY} sysctl -q -w net.ipv4.ip_forward=1 net.ipv6.conf.all.forwarding=1",
)
# Waits for a connection or a datagram on the port, in the namespace it runs in.
LISTEN = """
import socket, sys
kind, port, family = sys.argv[1:]
s = socket.socket(
    socket.AF_INET6 if family == "6" else socket.AF_INET,
    socket.SOCK_STREAM if kind == "tcp" else socket.SOCK_DGRAM,
)
s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
s.bind(("", int(port)))
s.settimeout(2.5)
print("ready", flush=True)
try:
    if kind == "tcp":
        s.listen()
        s.accept()
    else:
        s.recvfrom(16)
    print("arrived")
except OSError:
    pass
"""
SEND = """
import socket, sys
kind, address, port, family, source_port = sys.argv[1:]
s = socket.socket(
    socket.AF_INET6 if family == "6" else socket.AF_INET,
    socket.SOCK_STREAM if kind == "tcp" else socket.SOCK_DGRAM,
)
s.settimeout(1.5)
s.bind(("", int(source_port)))
try:
    s.connect((address, int(port))) if kind == "tcp" else s.sendto(b"x", (address, int(port)))
except OSError:
    pass
"""


def sh(command, check=True):
    return subprocess.run(command.split(), capture_output=True, text=True, check=check)


def in_ns(namespace, *command, **kwargs):
    return subprocess.run(["ip", "netns", "exec", namespace, *command], **kwargs)


def arrives(source, target, address, port, kind="tcp", source_port=0):
    """True when a connection or a datagram from the source namespace reaches a listener in the
    target namespace. The address is the one the source sends to. A source port of 0 is any."""
    family = "6" if ":" in address else "4"
    listener = subprocess.Popen(
        ["ip", "netns", "exec", target, "python3", "-c", LISTEN, kind, str(port), family],
        stdout=subprocess.PIPE,
        text=True,
    )
    assert listener.stdout.readline() == "ready\n"
    in_ns(
        source,
        "python3",
        "-c",
        SEND,
        kind,
        address,
        str(port),
        family,
        str(source_port),
        check=True,
    )
    out, _ = listener.communicate()
    return out.strip() == "arrived"


def render(**choices):
    """The firewall file for the page's choices, as the apply's template task writes it."""
    env = jinja2.Environment(trim_blocks=True, keep_trailing_newline=True)
    with open(TEMPLATE) as f:
        return env.from_string(f.read()).render(page=choices, firewall_file="firewall.nft")


# The firewall routes only for a network with a Wi-Fi password.
WITH_INTERNET = {"internet": True, "ap_password": "wifi-secret-42"}


def load(**choices):
    in_ns(GATEWAY, "nft", "-f", "-", input=render(**choices), text=True, check=True)


def wait_for_addresses():
    """IPv6 answers neighbour requests only once the link-local addresses have passed their
    duplicate check, which takes a second or two."""
    for _ in range(50):
        tentative = (sh(f"ip -n {name} -6 addr show tentative").stdout for name in NAMESPACES)
        if not any(tentative):
            return
        time.sleep(0.2)
