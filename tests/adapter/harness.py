"""What the adapter tests share: a wait helper, the reply of pmc and a fake sender control
socket."""

import json
import socket
import threading
import time


def wait_for(fn, seconds=5):
    end = time.time() + seconds
    while time.time() < end:
        result = fn()
        if result:
            return result
        time.sleep(0.1)
    return fn()


# The MAC address the adapter's SDP names while the sender follows its own clock.
SRC_MAC = "00:00:5e:00:53:21"

DATASETS = (
    "PORT_DATA_SET",
    "PARENT_DATA_SET",
    "TIME_STATUS_NP",
    "TIME_PROPERTIES_DATA_SET",
    "GRANDMASTER_SETTINGS_NP",
)


def pmc_reply(
    port_state="SLAVE",
    grandmaster="001122.fffe.334455",
    offset=120,
    utc_offset=37,
    announced_utc_offset=37,
    missing=None,
):
    """What pmc prints for the adapter's five GET commands, in that order. utc_offset is the value
    ptp4l applies (GRANDMASTER_SETTINGS_NP), announced_utc_offset the grandmaster's
    (TIME_PROPERTIES_DATA_SET). The local clock's flags in GRANDMASTER_SETTINGS_NP differ from the
    announced ones, as they do on the gateway. The dataset named by missing is left out."""
    fields = {
        "PORT_DATA_SET": f"portIdentity 001122.fffe.aabbcc-1\nportState {port_state}",
        "PARENT_DATA_SET": f"parentPortIdentity {grandmaster}-1\ngrandmasterIdentity {grandmaster}",
        "TIME_STATUS_NP": f"master_offset {offset}\ngmPresent true\ngmIdentity {grandmaster}",
        "TIME_PROPERTIES_DATA_SET": (
            f"currentUtcOffset {announced_utc_offset}\ncurrentUtcOffsetValid 1\nptpTimescale 1\n"
            "timeTraceable 1\nfrequencyTraceable 0"
        ),
        "GRANDMASTER_SETTINGS_NP": (
            f"clockClass 248\ncurrentUtcOffset {utc_offset}\ncurrentUtcOffsetValid 0\n"
            "ptpTimescale 0\ntimeTraceable 0\nfrequencyTraceable 0"
        ),
    }
    text = ""
    for seq, name in enumerate(DATASETS):
        text += f"sending: GET {name}\n"
        if name == missing:
            continue
        text += f"\t001122.fffe.aabbcc-1 seq {seq} RESPONSE MANAGEMENT {name} \n"
        text += "".join(f"\t\t{line}\n" for line in fields[name].splitlines())
    return text


class FakeSender:
    """Answers the sender's control commands on a Unix socket and records them. Each status answer
    counts more packets while it sends, as a running sender would. Its socket is bound to port
    40000, which differs from every destination port the tests use."""

    def __init__(self, path):
        self.commands = []
        # A frozen sender takes every command but sends nothing.
        self.frozen = False
        # A slow sender waits this long before it answers start.
        self.start_delay_s = 0.0
        # Commands it carries out but hangs up on without an answer, as when the reply is lost.
        self.unanswered = set()
        # The next starts it takes but doesn't send after.
        self.failed_starts = 0
        self.destination = None
        self.state = {
            "ok": True,
            "sending": False,
            "src_ip": "10.0.0.5",
            "src_port": 40000,
            "packets_sent": 0,
            "send_errors": 0,
            "utc_offset": 37,
            "clock_generation": None,
            "ssrc": 1234,
            "underflow": 0,
            "fifo_ms": 2.0,
        }
        self.server = socket.socket(socket.AF_UNIX)
        self.server.bind(path)
        self.server.listen()
        threading.Thread(target=self.serve, daemon=True).start()

    def serve(self):
        while True:
            conn, _ = self.server.accept()
            with conn:
                line = conn.recv(1024).decode().strip()
                self.commands.append(line)
                answer = self.answer(line.split())
                if line.split()[0] not in self.unanswered:
                    conn.sendall(json.dumps(answer).encode())

    def answer(self, words):
        if words[0] == "status":
            if self.state["sending"] and not self.frozen:
                self.state["packets_sent"] += 10
            return self.state
        if words[0] == "set":
            self.destination = (words[1], int(words[2]))
        if words[0] == "start" and self.failed_starts:
            self.failed_starts -= 1
            self.state["sending"] = False
            return {"ok": True}
        if words[0] == "start":
            time.sleep(self.start_delay_s)
            self.state["sending"] = True
            if len(words) == 3:
                self.state.update(utc_offset=int(words[1]), clock_generation=int(words[2]))
        if words[0] == "stop":
            self.state["sending"] = False
        return {"ok": True}
