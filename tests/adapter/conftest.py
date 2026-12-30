"""Runs nmos/adapter.py as a child process, with python3 -I as the gateway runs it, on a stage
folder that holds shims for the external tools.

Each shim appends its command line to <stage>/calls.log and prints the text in
<stage>/script/<name>.out, so a test scripts a tool's answer and reads back what the adapter ran.
A fake receiver writes its process ID to <stage>/rx.pid. Unless a test scripts its answer, the
pw-dump shim shows a node named rtp-rx whose PipeWire client is that process.
"""

import json
import os
import shutil
import signal
import subprocess
import tempfile
import time
import urllib.error
import urllib.request

import pytest

from harness import SRC_MAC, pmc_reply
from helpers import REPO, free_port

SHIM = """#!/bin/sh
stage=$(cd "$(dirname "$0")/../../.." && pwd)
name=$(basename "$0")
echo "$name $*" >> "$stage/calls.log"
[ ! -f "$stage/script/$name.out" ] || cat "$stage/script/$name.out"
"""

PW_DUMP = """[ ! -f "$stage/script/pw-dump.out" ] || exit 0
pid=$(cat "$stage/rx.pid" 2>/dev/null || echo 0)
cat <<EOF
[{"id": 50, "type": "PipeWire:Interface:Client", "info": {"props": {"pipewire.sec.pid": $pid}}},
 {"id": 42, "type": "PipeWire:Interface:Node",
  "info": {"state": "running", "props": {"node.name": "rtp-rx", "client.id": 50}}}]
EOF
"""

# A receiver that logs its command line, runs the test's shell snippet, and then plays until it is
# stopped. Its process ID is the one the adapter started, because setpriv and env exec it.
RECEIVER = """#!/bin/sh
stage={stage}
echo "$(basename "$0") $*" >> "$stage/calls.log"
echo $$ >> "$stage/pids"
{snippet}
echo $$ > "$stage/rx.pid"
exec sleep 60
"""


class Adapter:
    def __init__(self, stage, port):
        self.stage, self.port = stage, port

    def request(self, method, path, body=None):
        data = json.dumps(body).encode() if body is not None else None
        req = urllib.request.Request(
            f"http://127.0.0.1:{self.port}{path}", data=data, method=method
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()

    def patch(self, path, body):
        status, text = self.request("PATCH", path, body)
        return status, json.loads(text)

    def status(self):
        status, text = self.request("GET", "/api/v1/status")
        assert status == 200, text
        return json.loads(text)

    def log_lines(self):
        """What the adapter has printed so far."""
        with open(self.path("adapter.log")) as f:
            return f.read().splitlines()

    def calls(self):
        with open(os.path.join(self.stage, "calls.log")) as f:
            return f.read().splitlines()

    def path(self, *parts):
        return os.path.join(self.stage, *parts)

    def script(self, name, text):
        """Sets what the shim for tool name prints, in one step, so a poll never reads half."""
        path = self.path("script", name + ".out")
        with open(path + ".new", "w") as f:
            f.write(text)
        os.replace(path + ".new", path)

    def use_c_receiver(self, snippet=""):
        """Selects the C receiver and installs a fake rtp_rx that runs snippet before it plays."""
        with open(self.path("run", "rx-engine"), "w") as f:
            f.write("c")
        write_receiver(self.path("rtp_rx"), self.stage, snippet)


def write_shim(path, name):
    os.makedirs(path, exist_ok=True)
    with open(os.path.join(path, name), "w") as f:
        f.write(SHIM)
    os.chmod(os.path.join(path, name), 0o755)


def write_receiver(path, stage, snippet=""):
    with open(path, "w") as f:
        f.write(RECEIVER.format(stage=stage, snippet=snippet))
    os.chmod(path, 0o755)


def make_stage():
    stage = tempfile.mkdtemp(prefix="stage-")
    write_shim(os.path.join(stage, "root/usr/sbin"), "pmc")
    write_shim(os.path.join(stage, "root/usr/bin"), "pw-dump")
    with open(os.path.join(stage, "root/usr/bin/pw-dump"), "a") as f:
        f.write(PW_DUMP)
    write_receiver(os.path.join(stage, "root/usr/bin/pipewire"), stage)
    for d in ("run", "home", "script"):
        os.makedirs(os.path.join(stage, d))
    with open(os.path.join(stage, "script", "pmc.out"), "w") as f:
        f.write(pmc_reply())
    # A route script that only records how it was called.
    with open(os.path.join(stage, "aes67-route.sh"), "w") as f:
        f.write(f'echo "route $*" >> {stage}/calls.log\n')
    with open(os.path.join(stage, "calls.log"), "w"):
        pass
    # The adapter runs the tools as the unprivileged --pw-user, which has to write the log and the
    # process IDs.
    for d in (stage, *(os.path.join(stage, x) for x in ("run", "home"))):
        os.chmod(d, 0o777)
    os.chmod(os.path.join(stage, "calls.log"), 0o666)
    return stage


def start_adapter(stage, port, prefix, options):
    command = [*prefix, "python3", "-I", os.path.join(REPO, "nmos", "adapter.py")]
    command += ["--iface-ip", "10.0.0.5", "--port", str(port), "--stage", stage]
    command += ["--ctl-sock", os.path.join(stage, "run", "sender.ctl")]
    command += ["--pw-user", "nobody", "--rx-latency-ms", "20", "--quantum", "240", *options]
    output = open(os.path.join(stage, "adapter.log"), "w")
    return subprocess.Popen(command, stdout=output, stderr=subprocess.STDOUT, text=True), output


def wait_until_answering(a, proc):
    for _ in range(50):
        try:
            a.request("GET", "/api/v1/status")
            return
        except OSError:
            time.sleep(0.1)
    proc.kill()
    pytest.fail("adapter did not start: " + "\n".join(a.log_lines()))


def run_adapter(prefix=(), options=()):
    """Starts the adapter on a new stage, after the command prefix and with the extra options, and
    stops it afterwards."""
    stage = make_stage()
    port = free_port()
    proc, output = start_adapter(stage, port, prefix, options)
    a = Adapter(stage, port)
    wait_until_answering(a, proc)
    yield a
    proc.send_signal(signal.SIGTERM)
    proc.wait(timeout=10)
    output.close()
    # The adapter leaves its receiver running when it gets SIGTERM, so stop the fake ones here.
    if os.path.exists(a.path("pids")):
        for pid in open(a.path("pids")).read().split():
            subprocess.run(["kill", pid], stderr=subprocess.DEVNULL, check=False)
    shutil.rmtree(stage, ignore_errors=True)


@pytest.fixture
def adapter():
    yield from run_adapter()


@pytest.fixture
def adapter_as_its_user():
    """The adapter as on the gateway: it runs as the user it starts the receivers as."""
    yield from run_adapter(["setpriv", "--reuid=nobody", "--regid=nogroup", "--clear-groups"])


def run_in_clock_mode(mode):
    """The adapter in a clock mode, with 2 s of holdover and a MAC address for its SDP."""
    yield from run_adapter(
        options=("--clock-mode", mode, "--holdover-s", "2", "--src-mac", SRC_MAC)
    )


@pytest.fixture
def strict_adapter():
    yield from run_in_clock_mode("strict")


@pytest.fixture
def fallback_adapter():
    yield from run_in_clock_mode("fallback")
