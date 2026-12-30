"""The places of the identity check that the NMOS node and the network answer: IS-04 labels, the
sender SDP, IS-08 IDs and labels, and the mDNS AirPlay name."""

import json
import re
import urllib.request

import board
from board import EvidenceError


def get(url, text=False):
    try:
        with urllib.request.urlopen(url, timeout=10) as f:
            d = f.read().decode()
        return d if text else json.loads(d)
    except (OSError, ValueError) as error:
        raise EvidenceError(f"reading {url} failed: {type(error).__name__}: {error}")


def check(places, place, value, expect):
    ok = value == expect
    print(
        f"{'ok  ' if ok else 'FAIL'} {place:<34} {value!r}"
        + ("" if ok else f"   expected {expect!r}")
    )
    places.append((place, value, expect))


def check_is04(places, env, st):
    ip, name = env["GATEWAY_LAN_IP"], env["GATEWAY_NAME"]
    n4 = f"http://{ip}:{st.get('http_port', 3212)}/x-nmos/node/v1.3"
    check(places, "IS-04 node label", get(n4 + "/self")["label"], name)
    check(places, "IS-04 device label", get(n4 + "/devices")[0]["label"], name)
    check(places, "IS-04 sender label", get(n4 + "/senders")[0]["label"], f"{name} sender")
    check(places, "IS-04 receiver label", get(n4 + "/receivers")[0]["label"], f"{name} receiver")


def check_connection_api(places, env):
    ip, gid, name = env["GATEWAY_LAN_IP"], env["GATEWAY_ID"], env["GATEWAY_NAME"]
    node = f"http://{ip}:3215"
    sid = get(node + "/x-nmos/connection/v1.1/single/senders/")[0].strip("/")
    sdp = get(node + f"/x-nmos/connection/v1.1/single/senders/{sid}/transportfile", text=True)
    session_name = re.search(r"^s=(.*?)\r?$", sdp, re.M).group(1)
    check(places, "SDP session name (s=)", session_name, name)
    group = re.search(r"^c=IN IP4 ([\d.]+)", sdp, re.M).group(1)
    check(places, "SDP multicast group (c=)", group, "239." + ".".join(ip.split(".")[2:]) + ".1")
    cm = node + "/x-nmos/channelmapping/v1.0"
    inputs = [f"input_airplay_{gid}", f"input_network_{gid}"]
    check(places, "IS-08 inputs", sorted(i.strip("/") for i in get(cm + "/inputs/")), inputs)
    outputs = [i.strip("/") for i in get(cm + "/outputs/")]
    check(places, "IS-08 outputs", outputs, [f"output_analog_{gid}"])
    labels = [get(f"{cm}/inputs/{i}/properties")["name"] for i in inputs]
    labels.append(get(f"{cm}/outputs/output_analog_{gid}/properties")["name"])
    check(places, "IS-08 labels", labels, [f"rpi-airplay_{gid}", f"network_{gid}", f"analog_{gid}"])


def check_mdns(places, name):
    run = board.run_command(["timeout", "5", "dns-sd", "-B", "_raop._tcp", "local."])
    if run.rc == -1:
        raise EvidenceError(f"dns-sd or timeout is not available on the Mac: {run.err}")
    names = re.findall(r"_raop\._tcp\.\s+[0-9A-Fa-f]+@(\S+)", run.out)
    check(places, "mDNS AirPlay name (seen once)", names.count(name), 1)
