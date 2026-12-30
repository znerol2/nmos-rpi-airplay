"""A fake release to run scripts/aes67-gateway-run.sh as aes67-gateway.service would.

The fake release links scripts/ and nmos/ to the repository, so the real runner, settings
helper, route script and adapter run. Its programs (bin/) and its staged PipeWire (root/) are
shims that log their command lines to <release>/calls.log. The tests change a shim with
Release.shim, the graph that pw-dump shows with Release.graph, and the settings with
Release.settings. The runner's four systemd folders are temporary folders.
"""

import json
import os
import signal
import subprocess
import time

from helpers import REPO, free_port

# Each shim logs its command line to calls.log in the release, which is `up` folders above it.
LOG_CALL = 'echo "$(basename "$0") $*" >> "$(dirname "$0")/{up}/calls.log"\n'

SHIMS = {
    # pipewire listens on its socket, so the runner finds the graph.
    "root/usr/bin/pipewire": "exec python3 -c 'import os, socket, time\n"
    "s = socket.socket(socket.AF_UNIX)\n"
    's.bind(os.path.join(os.environ["PIPEWIRE_RUNTIME_DIR"], os.environ["PIPEWIRE_REMOTE"]))\n'
    "time.sleep(600)'\n",
    "root/usr/bin/wireplumber": "exec sleep 600\n",
    "root/usr/bin/pw-metadata": "",
    "root/usr/bin/pw-cli": "",
    # The capture: pw-cat shows its ports while it runs. HOME is the runner's home folder.
    "root/usr/bin/pw-cat": 'touch "$HOME/capture-up"\nexec sleep 600\n',
    "root/usr/bin/pw-link": '[ "$1" != -i ] || [ ! -e "$HOME/capture-up" ] || '
    "printf 'sender-input:input_FL\\nsender-input:input_FR\\n'\n",
    "root/usr/bin/pw-dump": 'cat "$(dirname "$0")/../../../graph.json"\n',
    # A real-time class needs privileges that the test container doesn't have.
    "root/usr/bin/chrt": 'shift 2\nexec "$@"\n',
    "root/usr/sbin/pmc": 'cat "$(dirname "$0")/../../../pmc.out"\n',
    # The sender answers on its control socket, as the adapter expects.
    "bin/aes67-sender": "exec python3 -c '"
    "import json, socket, sys\n"
    "args = sys.argv[1:]\n"
    's = socket.socket(socket.AF_UNIX); s.bind(args[args.index("--control") + 1]); s.listen()\n'
    "while True:\n"
    "    c, _ = s.accept(); c.recv(1024)\n"
    '    answer = {"ok": True, "sending": False, "src_ip": "", "src_port": 0}\n'
    "    c.sendall(json.dumps(answer).encode())\n"
    '    c.close()\' "$@"\n',
    # The node answers its Node API, and, like the real node, exits with status 1 when
    # aes67_poll_ms is 0.
    "bin/aes67-nmos": "exec /usr/bin/python3 -c '"
    "import http.server, json, sys\n"
    "settings = json.load(open(sys.argv[1]))\n"
    'if settings.get("aes67_poll_ms") == 0: sys.exit(1)\n'
    "class H(http.server.BaseHTTPRequestHandler):\n"
    "    def do_GET(self): self.send_response(200); self.end_headers()\n"
    'http.server.HTTPServer(("127.0.0.1", settings["http_port"]), H).serve_forever()\' "$@"\n',
    "host/amixer": "",
    "host/vcgencmd": "",
    "host/systemd-notify": 'echo "$*" >> "$(dirname "$0")/../ready"\n',
}

IDENTITY = """GATEWAY_LAN_IP=192.0.2.21
GATEWAY_GW=192.0.2.254
GATEWAY_MAC=00:00:5e:00:53:21
GATEWAY_ID=123abc
GATEWAY_NAME=rpi-airplay-123abc
GATEWAY_AIRPLAY_NAME="rpi-airplay-123abc"
"""

# The gateway that takes its address from a lease: identity.env has no router and no address.
DHCP_IDENTITY = IDENTITY.replace("GATEWAY_LAN_IP=192.0.2.21", "GATEWAY_LAN_IP=dhcp").replace(
    "GATEWAY_GW=192.0.2.254\n", ""
)

DRIVER = {
    "type": "PipeWire:Interface:Node",
    "info": {"props": {"node.name": "alsa-hw0", "node.driver": True}},
}


class Release:
    def __init__(self, base):
        self.base = base
        self.path = os.path.join(base, "release")
        self.run = os.path.join(base, "run")
        self.state = os.path.join(base, "state")
        self.logs = os.path.join(base, "logs")
        self.config = os.path.join(base, "etc")
        self.node_port = free_port()
        # The runner finds the lease next to its own runtime folder, as /run/aes67-dhcp does.
        self.lease_file = os.path.join(base, "aes67-dhcp", "lease.env")
        for d in (self.run, self.state, self.logs, self.config, os.path.join(self.path, "bin")):
            os.makedirs(d, exist_ok=True)
        os.symlink(os.path.join(REPO, "scripts"), os.path.join(self.path, "scripts"))
        os.symlink(os.path.join(REPO, "nmos"), os.path.join(self.path, "nmos"))
        for name, body in SHIMS.items():
            self.shim(name, body)
        with open(os.path.join(self.path, "pmc.out"), "w") as f:
            f.write(pmc_reply())
        with open(os.path.join(self.config, "identity.env"), "w") as f:
            f.write(IDENTITY)
        with open(os.path.join(self.config, "sink-defaults.json"), "w") as f:
            f.write("{}")
        self.graph([DRIVER])
        self.settings({})
        self.proc = None

    def shim(self, name, body):
        path = os.path.join(self.path, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            up = "/".join([".."] * name.count("/"))
            f.write("#!/bin/sh\n" + LOG_CALL.format(up=up) + body)
        os.chmod(path, 0o755)

    def dhcp(self):
        """Makes the gateway take its address from a lease, which lease() writes."""
        with open(os.path.join(self.config, "identity.env"), "w") as f:
            f.write(DHCP_IDENTITY)

    def lease(self, ip="192.0.2.21", router="192.0.2.254"):
        """Writes the lease as aes67-dhcp-event.sh does: a new file that replaces the old one."""
        os.makedirs(os.path.dirname(self.lease_file), exist_ok=True)
        with open(self.lease_file + ".new", "w") as f:
            f.write(f"GATEWAY_LAN_IP={ip}\nGATEWAY_GW={router}\n")
        os.replace(self.lease_file + ".new", self.lease_file)

    def graph(self, nodes):
        with open(os.path.join(self.path, "graph.json"), "w") as f:
            json.dump(nodes, f)

    def settings(self, extra, indent=2):
        """Writes settings.json with the node port and extra, pretty-printed by default."""
        settings = dict({"http_port": self.node_port, "aes67_interface": "ptpmv0"}, **extra)
        with open(os.path.join(self.config, "settings.json"), "w") as f:
            json.dump(settings, f, indent=indent)

    def start(self):
        env = dict(
            os.environ,
            PATH=os.path.join(self.path, "host") + ":" + os.environ["PATH"],
            RUNTIME_DIRECTORY=self.run,
            STATE_DIRECTORY=self.state,
            LOGS_DIRECTORY=self.logs,
            CONFIGURATION_DIRECTORY=self.config,
        )
        runner = os.path.join(self.path, "scripts", "aes67-gateway-run.sh")
        self.proc = subprocess.Popen(
            ["sh", runner], env=env, stderr=subprocess.PIPE, text=True, start_new_session=True
        )

    def wait(self, seconds=45):
        """The runner's exit status, or None when it reported ready first or still runs."""
        end = time.time() + seconds
        while time.time() < end:
            if self.proc.poll() is not None:
                return self.proc.returncode
            if self.ready():
                return None
            time.sleep(0.2)
        return self.proc.poll()

    def ready(self):
        return os.path.exists(os.path.join(self.path, "ready"))

    def journal(self):
        """What the runner wrote to systemd's journal, its standard error. Its children keep the
        stream open, so this stops them first."""
        self.stop()
        return self.proc.stderr.read()

    def calls(self, name):
        with open(os.path.join(self.path, "calls.log")) as f:
            return [c for c in f.read().splitlines() if c.startswith(name + " ")]

    def stop(self):
        if self.proc and self.proc.poll() is None:
            os.killpg(self.proc.pid, signal.SIGTERM)
            self.proc.wait(timeout=10)
        if self.proc:
            # The runner's children are in its process group: the graph, the adapter, the node.
            subprocess.run(["pkill", "-KILL", "-g", str(self.proc.pid)], check=False)


def pmc_reply():
    return (
        "sending: GET PORT_DATA_SET\n\t\tportState SLAVE\n"
        "sending: GET TIME_STATUS_NP\n\t\tmaster_offset 120\n\t\tgmPresent true\n"
    )
