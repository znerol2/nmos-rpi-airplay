"""Reads and changes the gateway through its NMOS connection and channel mapping interfaces."""

import json
import os
import sys
import time
import urllib.request

GW = os.environ.get("GW_URL", "")
if not GW:
    print(
        "ERROR set GW_URL to the gateway node, for example GW_URL=http://192.0.2.22:3215 "
        "(there is no default)"
    )
    sys.exit(1)
CM = GW + "/x-nmos/channelmapping/v1.0"
BASE_IN = {"ap": "input_airplay", "rx": "input_network"}  # base names; the node adds _<GATEWAY_ID>
BASE_OUT = "output_analog"
IN = BASE_IN  # the valid route names, for checking the arguments
_ids = {}


def is08_ids():
    """The IS-08 IDs of this node. Each is the base name, or the base name followed by _<suffix>.
    Fails if the node lists none or more than one."""
    if not _ids:

        def pick(kind, base):
            hit = [
                i.strip("/")
                for i in call(f"{CM}/{kind}/")
                if i.strip("/") == base or i.strip("/").startswith(base + "_")
            ]
            if len(hit) != 1:
                raise RuntimeError(
                    f"expected one IS-08 {kind[:-1]} named {base}[_suffix], found {hit}"
                )
            return hit[0]

        _ids["in"] = {k: pick("inputs", v) for k, v in BASE_IN.items()}
        _ids["out"] = pick("outputs", BASE_OUT)
    return _ids["in"], _ids["out"]


def call(url, method="GET", body=None, timeout=15):
    r = urllib.request.Request(
        url,
        method=method,
        data=None if body is None else json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(r, timeout=timeout) as f:
        return json.loads(f.read().decode() or "null")


def conn(base):
    return base + "/x-nmos/connection/v1.1/single"


def sender_enabled(base, sid):
    return bool(call(f"{conn(base)}/senders/{sid}/active")["master_enable"])


def route_now():
    ins, out = is08_ids()
    m = call(CM + "/map/active")["map"][out]
    a, b = m["0"]["input"], m["1"]["input"]
    names = {v: k for k, v in ins.items()}
    return names.get(a, a) if a == b else f"{a}/{b}"


def receivers(base):
    out = []
    for rid in call(f"{conn(base)}/receivers/"):
        rid = rid.strip("/")
        a = call(f"{conn(base)}/receivers/{rid}/active")
        out.append(f"{rid[:8]}:enable={str(bool(a['master_enable'])).lower()}")
    return ",".join(out)


def set_sender(base, sid, on):
    if sender_enabled(base, sid) == on:
        # already in the wanted state: send nothing, so a running stream stays untouched
        return False
    call(
        f"{conn(base)}/senders/{sid}/staged",
        "PATCH",
        {"master_enable": on, "activation": {"mode": "activate_immediate"}},
    )
    for _ in range(10):
        if sender_enabled(base, sid) == on:
            return True
        time.sleep(1)
    raise RuntimeError(f"sender {sid[:8]} did not reach master_enable={on}")


def gw_sender_id():
    """The ID of the one sender of the gateway, read from the node."""
    ids = [i.strip("/") for i in call(f"{conn(GW)}/senders/")]
    if len(ids) != 1:
        raise RuntimeError(f"expected one sender on {GW}, found {ids}")
    return ids[0]


def restart_receiver():
    """Deactivate and reactivate the gateway receiver with the staged SDP, so the adapter stops and
    starts only rtp_rx."""
    rid = call(f"{conn(GW)}/receivers/")[0].strip("/")
    cur = call(f"{conn(GW)}/receivers/{rid}/staged")
    keep = {k: cur[k] for k in ("sender_id", "transport_file", "transport_params") if k in cur}
    call(
        f"{conn(GW)}/receivers/{rid}/staged",
        "PATCH",
        {"master_enable": False, "activation": {"mode": "activate_immediate"}},
    )
    time.sleep(2)
    call(
        f"{conn(GW)}/receivers/{rid}/staged",
        "PATCH",
        dict(keep, master_enable=True, activation={"mode": "activate_immediate"}),
    )
    for _ in range(15):
        if call(f"{conn(GW)}/receivers/{rid}/active")["master_enable"]:
            return
        time.sleep(1)
    raise RuntimeError("the gateway receiver did not come back")
