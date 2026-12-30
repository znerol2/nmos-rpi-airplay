#!/usr/bin/env python3
"""The adapter of the aes67-nmos node: the process that does the audio work on the gateway.

The node never touches audio. It sends everything to this process over HTTP on localhost:
GET /api/v1/status, and PATCH /api/v1/sender, /receiver and /route. The fields are in
docs/adapter-contract.md, and mock_adapter.py serves the same contract. The process runs
in the media namespace, as the gateway's service user.

Each job has its own module:
  - adapter_http: the HTTP server, and adapter_status: the status it answers.
  - clock_worker: polls ptp4l with `pmc` and starts or stops the sender as the clock mode of
    clock_policy.py asks. ptp_clock.py holds the clock rules.
  - sender_control: the sender's control socket and the PATCH. sender_sdp: the sender's SDP.
  - rx_process, rx_launch, rx_stream: the receiver. One process runs per activation, either a
    PipeWire client with the rtp-source module or, with --rx-engine c, rtp_rx. Both show up in
    the graph as rtp-rx. An SDP whose ts-refclk names another grandmaster or domain is refused.
  - route: the route script (ap, rx, none).

Two locks: state_lock guards the shared state for short moments, and change_lock lets one change
run at a time, across its waits: a PATCH, or a command of the clock worker. Only a PATCH changes
the sender and receiver state, and it writes them under state_lock, so a status request never
waits for a change.

Usage: adapter.py --iface-ip 192.0.2.21 [--port 8090] [--stage /run/aes67-gateway] [--lock-ns
250000] [--holdover-s 30] [--clock-mode strict] [--quantum 480]
"""

import os
import sys
import threading

# python3 -I leaves the script's own folder off the import path, and the other modules sit next
# to it.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import adapter_config
import adapter_http
import adapter_state
import clock_worker


def main():
    adapter_state.configure(adapter_config.parse_args())
    threading.Thread(target=clock_worker.poll_ptp, daemon=True).start()
    threading.Thread(target=clock_worker.follow_clock, daemon=True).start()
    adapter_http.serve()


if __name__ == "__main__":
    main()
