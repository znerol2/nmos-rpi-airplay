#!/usr/bin/env python3
"""Controls the gateway through its NMOS interfaces. Run it on the Mac.
Set GW_URL to the gateway node, for example GW_URL=http://192.0.2.22:3215. There is no default.
The script reads the sender, receiver and IS-08 IDs from the node. Every command prints exactly
one line, "OK ..." or "ERROR ...", and exits 0 or 1.
  python3 -I nmos_control.py status
  python3 -I nmos_control.py gw-sender on|off
      IS-05 master_enable of the gateway sender (the 125 us AirPlay stream)
  python3 -I nmos_control.py gw-receiver restart
      IS-05: switch the gateway receiver off, then on again with the same SDP (restarts only rtp_rx)
  python3 -I nmos_control.py route ap|rx
      IS-08: gateway analog output takes AirPlay (ap) or the network stream (rx)
A command checks a change by reading the state back. It fails if the state is not the wanted one
after 10 seconds.
"""
import os
import sys
import time
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nmos_calls import (
    CM,
    GW,
    IN,
    call,
    gw_sender_id,
    is08_ids,
    receivers,
    restart_receiver,
    route_now,
    sender_enabled,
    set_sender,
)


def stamp():
    return time.strftime("%H:%M:%S")


def print_status():
    sender = "on" if sender_enabled(GW, gw_sender_id()) else "off"
    print(
        f"OK status time={stamp()} route={route_now()} gw_sender={sender} "
        f"gw_receivers=[{receivers(GW)}]"
    )


def print_sender(state):
    changed = set_sender(GW, gw_sender_id(), state == "on")
    print(f"OK gw-sender {state} {'changed' if changed else 'unchanged'} time={stamp()}")


def route_body(out, src):
    action = {"0": {"input": src, "channel_index": 0}, "1": {"input": src, "channel_index": 1}}
    return {"action": {out: action}, "activation": {"mode": "activate_immediate"}}


def set_route(name):
    ins, out = is08_ids()
    if route_now() == name:
        print(f"OK route {name} unchanged time={stamp()}")
        return
    call(CM + "/map/activations", "POST", route_body(out, ins[name]))
    for _ in range(10):
        if route_now() == name:
            print(f"OK route {name} changed time={stamp()}")
            return
        time.sleep(1)
    raise RuntimeError(f"route did not become {name} (now {route_now()})")


def main():
    a = sys.argv[1:]
    if a == ["status"]:
        print_status()
    elif len(a) == 2 and a[0] == "gw-sender" and a[1] in ("on", "off"):
        print_sender(a[1])
    elif a == ["gw-receiver", "restart"]:
        restart_receiver()
        print(f"OK gw-receiver restart time={stamp()}")
    elif len(a) == 2 and a[0] == "route" and a[1] in IN:
        set_route(a[1])
    else:
        print(
            "ERROR usage: nmos_control.py status | gw-sender on|off | gw-receiver restart"
            " | route ap|rx"
        )
        return 1
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except urllib.error.HTTPError as e:
        print(f"ERROR http {e.code} {e.read().decode()[:160]!r}")
        sys.exit(1)
    except Exception as e:
        print(f"ERROR {type(e).__name__}: {e}")
        sys.exit(1)
