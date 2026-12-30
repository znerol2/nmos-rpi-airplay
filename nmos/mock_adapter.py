#!/usr/bin/env python3
"""The mock adapter for the aes67-nmos node. It stands in for the real adapter (adapter.py), keeps
state only and touches no audio. The node tests use it.

API (the same contract as adapter.py, described in docs/adapter-contract.md):
  GET   /api/v1/status         ptp, sender (with its SDP), receiver and route state
  PATCH /api/v1/sender         {active, dst_ip, dst_port, src_ip}
  PATCH /api/v1/receiver       {active, interface_ip, port, multicast_ip, source_ip, sdp}
  PATCH /api/v1/route          {route: "ap"|"rx"|"none"}  what the analog output plays
A change that fails changes nothing.
Test controls (not part of the contract):
  POST  /mock/ptp              {"state": "valid"|"holdover"|"invalid", "gmid": "02-00-...",
        "domain": 127, "utc_offset": 37, "traceable": bool}  change the reported clock
  POST  /mock/fail             {"sender": "message"|null, "receiver": "message"|null, "route":
        "message"|null}  make the next PATCHes fail
  POST  /mock/route            {"route": "ap"|"rx"|"none"}  change the route as a local command
        would
  POST  /mock/sender           {"sending": bool, "clock": "ptp"|"internal", "src_port": int}
        stop or start the sender while its activation stays, change the clock the SDP names, as
        the clock rules would, or change its bound port, as a restart would
  POST  /mock/slow             {"receiver": seconds}  the next receiver activation first shows
        no receiver in the status for that long, as the adapter does while it replaces one
Usage: mock_adapter.py [--port 8090] [--iface-ip 192.0.2.134] [--gmid 02-00-00-FF-FE-00-00-01]
[--domain 127]
"""

import argparse
import json
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import mock_controls
import mock_receiver
import mock_sender
import mock_state
from mock_state import lock, state

PATCHES = {
    "/api/v1/sender": mock_sender.patch_sender,
    "/api/v1/receiver": mock_receiver.patch_receiver,
    "/api/v1/route": mock_controls.patch_route,
}
CONTROLS = {
    "/mock/ptp": mock_controls.set_ptp,
    "/mock/fail": mock_controls.set_fail,
    "/mock/route": mock_controls.set_route,
    "/mock/sender": mock_sender.set_sender,
    "/mock/slow": mock_controls.set_slow,
}


def status():
    snapshot = json.loads(json.dumps(state))
    snapshot.pop("fail", None)
    snapshot.pop("slow", None)
    snapshot["sender"]["sdp"] = mock_sender.sender_sdp(state["sender"], state["ptp"])
    snapshot["uptime_s"] = int(time.time() - mock_state.started)
    return snapshot


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *a):
        print(
            time.strftime("%H:%M:%S"),
            self.command,
            self.path,
            "->",
            fmt % a if a else "",
            flush=True,
        )

    def reply(self, code, obj):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def body(self):
        n = int(self.headers.get("Content-Length") or 0)
        try:
            return json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return None

    def do_GET(self):
        with lock:
            if self.path == "/api/v1/status":
                return self.reply(200, status())
        self.reply(404, {"error": "not found"})

    def dispatch(self, routes):
        """Runs the handler of the path under the lock, with the JSON object in the body."""
        b = self.body()
        if not isinstance(b, dict):
            return self.reply(400, {"error": "body is not a JSON object"})
        if routes is PATCHES and self.path == "/api/v1/receiver" and b.get("active"):
            mock_receiver.stop_receiver_for_a_while()
        with lock:
            if self.path in routes:
                return self.reply(*routes[self.path](b))
        self.reply(404, {"error": "not found"})

    def do_PATCH(self):
        self.dispatch(PATCHES)

    def do_POST(self):
        self.dispatch(CONTROLS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8090)
    ap.add_argument("--bind", default="127.0.0.1")
    ap.add_argument("--iface-ip", default="127.0.0.1")
    ap.add_argument("--gmid", default="02-00-00-FF-FE-00-00-01")
    ap.add_argument("--domain", type=int, default=127)
    mock_state.configure(ap.parse_args())
    ThreadingHTTPServer((mock_state.args.bind, mock_state.args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
