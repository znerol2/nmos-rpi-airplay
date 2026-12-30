"""A fake gateway for the status writer: an adapter's answer, the folders and programs it reads,
and a helper that runs the writer's cycles against them."""

import json
import os
import sys

from helpers import REPO

sys.path.insert(0, os.path.join(REPO, "status"))

import writer

with open(os.path.join(REPO, "tests", "fixtures", "status.json")) as f:
    FIXTURE = json.load(f)

PMC_REPLY = """sending: GET CURRENT_DATA_SET
\t020000.fffe.000002-1 seq 0 RESPONSE MANAGEMENT CURRENT_DATA_SET
\t\tstepsRemoved     1
\t\toffsetFromMaster 820.0
\t\tmeanPathDelay    34200.0
sending: GET PORT_DATA_SET
\t020000.fffe.000002-1 seq 1 RESPONSE MANAGEMENT PORT_DATA_SET
\t\tportIdentity            020000.fffe.000002-1
\t\tportState               SLAVE
"""


def adapter_status():
    """The adapter's answer for the fixture's gateway, with the packet totals and fields the
    writer leaves out."""
    status = {
        "ptp": {**FIXTURE["ptp"], "locked": True, "generation": 1},
        "sender": {**FIXTURE["sender"], "packets": 50000, "src_port": 49152},
        "receiver": {**FIXTURE["receiver"], "packets": None, "interface_ip": "192.0.2.10"},
        "route": {"desired": "ap", "applied": "ap"},
        "uptime_s": 60,
    }
    del status["sender"]["packets_per_s"]
    del status["receiver"]["packets_per_s"]
    return status


class Gateway:
    """The fake gateway's folders and programs. Tests change its files and its adapter's answer."""

    def __init__(self, folder):
        self.folder = folder
        self.adapter = adapter_status()
        for name in ("run", "out", "config", "bin", "sys/class/net/ptpmv0"):
            os.makedirs(folder / name)
        os.makedirs(folder / "sys/class/thermal/thermal_zone0")
        self.write("config/settings.json", "{}\n")
        self.write("run/airplay-state", "state=playing\nname=Studio iPad\n")
        self.write("run/airplay-volume", "volume_db=-12.0\n")
        self.write("run/nmos-registration", FIXTURE["nmos"]["registry"] + "\n")
        self.write("sys/class/net/ptpmv0/speed", "100\n")
        self.write("sys/class/thermal/thermal_zone0/temp", "48200\n")
        self.write("pmc.out", PMC_REPLY)
        self.program("pmc", f"cat {folder}/pmc.out\n[ ! -e {folder}/pmc.fails ] || exit 1\n")
        self.program("systemctl", "echo active\necho active\nexit 0\n")

    def write(self, name, text):
        with open(self.folder / name, "w") as f:
            f.write(text)

    def program(self, name, body):
        self.write(f"bin/{name}", "#!/bin/sh\n" + body)
        os.chmod(self.folder / "bin" / name, 0o755)

    def argv(self, adapter_url):
        f = self.folder
        options = {
            "--out": f / "out",
            "--config": f / "config",
            "--adapter": adapter_url,
            "--pmc": f / "bin/pmc",
            "--gateway-run": f / "run",
            "--sys": f / "sys",
        }
        return [str(word) for option in options.items() for word in option]

    def args(self, adapter_url):
        return writer.parse_args(self.argv(adapter_url))


def run_cycles(gateway, count=1, url=None):
    args = gateway.args(url or gateway.url)
    memory = writer.new_memory()
    for _ in range(count):
        writer.cycle(args, 127, memory)
    with open(gateway.folder / "out" / "status.json") as f:
        return json.load(f)
