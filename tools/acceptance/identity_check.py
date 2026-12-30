#!/usr/bin/env python3
"""Identity check, run on the Mac:

    PI_HOST=<SSH destination of one gateway> python3 -I tools/acceptance/identity_check.py

Reads /etc/aes67-gateway/identity.env on the gateway and prints every place the identity appears:
host name, live and transient AirPlay name, node settings (aes67_name, aes67_id), IS-04 node,
device, sender and receiver labels, the sender SDP (session name and multicast group), the IS-08
input and output IDs and labels, and the mDNS AirPlay name.
PI_HOST is the SSH destination as ssh takes it: an address, user@address or an alias from your
ssh config. Needs ssh key access to the gateway, the NMOS node on port 3215 (connection, IS-08)
and 3212 (IS-04), and python3, dns-sd and timeout on the Mac. No sudo.
The last line is RESULT PASS, FAIL or INVALID (see acceptance.py). It is FAIL when two places
disagree, and INVALID when a read fails. INVALID names the host and the failed read, for example
the ssh command.
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import board
from acceptance import Verdict
from board import EvidenceError
from identity_places import check, check_connection_api, check_is04, check_mdns

HOST = None


def read_ssh(host, command, run):
    """The output of an ssh command, or an error that names the host and the command."""
    if run.rc != 0:
        reason = run.err.strip()[:100]
        raise EvidenceError(f"ssh to {host} failed (exit {run.rc}) for `{command}`: {reason}")
    return run.out


def ssh(cmd):
    run = board.ssh(HOST, cmd)
    return read_ssh(HOST, cmd, run)


def gateway_name(model, gid):
    """The name the playbook gives: "rpi4-airplay-<id>" on a Raspberry Pi 4, "rpi-airplay-<id>"
    for a model string without a generation."""
    generation = re.match(r"Raspberry Pi (\d+)", model)
    return f"rpi{generation.group(1) if generation else ''}-airplay-{gid}"


def conf_name(text):
    """The name a shairport-sync configuration sets, or None. Comment lines don't count: the
    stock sample names "${SPS_NAME}" only in one."""
    setting = re.search(r'^\s*name\s*=\s*"([^"]*)"', text, re.M)
    return setting and setting.group(1)


def read_env():
    text = ssh("cat /etc/aes67-gateway/identity.env")
    env = {m[0]: m[2] for m in re.findall(r'^(\w+)=("?)(.*?)\2$', text, re.M)}
    for k in ("GATEWAY_LAN_IP", "GATEWAY_ID", "GATEWAY_NAME", "GATEWAY_AIRPLAY_NAME"):
        if not env.get(k):
            raise EvidenceError(f"identity.env on {HOST} has no {k}")
    return env


def check_gateway_files(places, env):
    """The places on the gateway itself. Returns the node settings."""
    ip, gid, name = env["GATEWAY_LAN_IP"], env["GATEWAY_ID"], env["GATEWAY_NAME"]
    print(f"identity.env on {HOST}: id={gid} name={name} lan={ip} mac={env.get('GATEWAY_MAC')}")
    serial = ssh("awk '/^Serial/{print substr($3,length($3)-5)}' /proc/cpuinfo").strip()
    check(places, "id = last 6 digits of CPU serial", gid, serial)
    model = ssh("tr -d '\\0' < /proc/device-tree/model")
    check(places, "name = rpi<generation>-airplay-<id>", name, gateway_name(model, gid))
    check(places, "host name", ssh("hostname").strip(), name)
    check(places, "AirPlay name in identity.env", env["GATEWAY_AIRPLAY_NAME"], name)
    # A playbook install leaves the stock sample here, which names no service.
    live = conf_name(ssh("cat /etc/shairport-sync.conf"))
    if live is not None:
        check(places, "live shairport-sync.conf name", live, name)
    transient_file = "/run/aes67-gateway/work/gateway/shairport.conf"
    tr = re.search(r'name = "([^"]*)"', ssh(f"cat {transient_file}"))
    check(places, "transient shairport.conf name", tr and tr.group(1), name)
    st = json.loads(ssh("cat /run/aes67-gateway/work/gateway/settings.json"))
    check(places, "settings.json aes67_name", st.get("aes67_name"), name)
    check(places, "settings.json aes67_id", st.get("aes67_id"), gid)
    check(places, "settings.json host_address", st.get("host_address"), ip)
    return st


def judge(places, unread=None):
    v = Verdict()
    v.need(unread is None and places, unread or "no place was checked")
    for place, value, expect in places:
        v.meet(value == expect, f"{place}: {value!r}, expected {expect!r}")
    return v


def main():
    global HOST
    HOST = os.environ.get("PI_HOST") or sys.exit(
        "set PI_HOST to the gateway's SSH destination (no default)"
    )
    places, unread = [], None
    try:
        env = read_env()
        st = check_gateway_files(places, env)
        check_is04(places, env, st)
        check_connection_api(places, env)
        check_mdns(places, env["GATEWAY_NAME"])
    except (EvidenceError, KeyError, IndexError, AttributeError) as error:
        unread = f"unexpected reply: {type(error).__name__}: {error}"
        unread = str(error) if isinstance(error, EvidenceError) else unread
    judge(places, unread).finish()


if __name__ == "__main__":
    main()
