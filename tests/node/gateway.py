"""A gateway for the node tests: nmos/mock_adapter.py and the node built from nmos/src, each on
free ports, and requests to both."""

import json
import os
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

import pytest

from helpers import REPO, free_port

GMID = "00-11-22-FF-FE-33-44-55"
STOP = {"master_enable": False, "activation": {"mode": "activate_immediate"}}


def request(method, port, path, body=None):
    """Sends a request to 127.0.0.1 and returns the status code and the body as text."""
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(
        f"http://127.0.0.1:{port}{path}",
        data=data,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def http(method, port, path, body=None):
    status, text = request(method, port, path, body)
    return status, json.loads(text)


def wait_for(check, seconds=5):
    """Calls check until it returns a true value or the time is up, and returns its last value."""
    end = time.monotonic() + seconds
    while True:
        value = check()
        if value or time.monotonic() > end:
            return value
        time.sleep(0.2)


class Gateway:
    def __init__(self, binary, folder, log_path):
        self.binary, self.folder, self.log_path = binary, folder, log_path
        # The node advertises one interface by name and address. In the container that is eth0.
        self.ip = socket.gethostbyname(socket.gethostname())
        self.node_port, self.conn_port, self.map_port, self.mock_port = (
            free_port() for _ in range(4)
        )
        self.state_path = os.path.join(folder, "state.json")
        self.registration_path = os.path.join(folder, "nmos-registration")
        self.mock_proc = self.node_proc = self.log = None

    def start(self, settings=None, saved=None, prepare=None, ready=True):
        """Starts the mock, runs prepare(self) once it answers, then starts the node. With ready,
        waits until the node lists its receiver."""
        if saved is not None:
            with open(self.state_path, "w") as f:
                json.dump(saved, f)
        self.mock_proc = subprocess.Popen(
            [sys.executable, os.path.join(REPO, "nmos", "mock_adapter.py")]
            + ["--port", str(self.mock_port), "--iface-ip", self.ip, "--gmid", GMID],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if not wait_for(self.mock_answers, 10):
            pytest.fail("the mock adapter did not answer")
        if prepare:
            prepare(self)
        settings_path = os.path.join(self.folder, "settings.json")
        with open(settings_path, "w") as f:
            json.dump(self.settings(settings or {}), f)
        self.log = open(self.log_path, "w")
        self.node_proc = subprocess.Popen(
            [self.binary, settings_path], stdout=self.log, stderr=subprocess.STDOUT
        )
        if ready and not wait_for(self.receivers, 20):
            pytest.fail("node did not publish its receiver; see " + self.log_path)

    def settings(self, extra):
        """The test's settings and extra. A key that extra sets to None is left out."""
        settings = {
            "http_port": self.node_port,
            "connection_port": self.conn_port,
            "channelmapping_port": self.map_port,
            "aes67_state_file": self.state_path,
            "aes67_registration_file": self.registration_path,
            "events_port": -1,
            "host_address": self.ip,
            "host_addresses": [self.ip],
            "aes67_interface": "eth0",
            "aes67_adapter": f"http://127.0.0.1:{self.mock_port}",
            "seed_id": "3f1d2c1a-8e0b-4a27-9f64-2f0b1c9a7e11",
            **extra,
        }
        return {key: value for key, value in settings.items() if value is not None}

    def stop(self):
        for proc in (self.node_proc, self.mock_proc):
            if proc:
                proc.terminate()
                proc.wait(timeout=10)
        if self.log:
            self.log.close()

    def mock_answers(self):
        try:
            return request("GET", self.mock_port, "/api/v1/status")[0] == 200
        except OSError:
            return False

    def receivers(self):
        try:
            return http("GET", self.node_port, "/x-nmos/node/v1.3/receivers")[1]
        except OSError:
            return []

    def exit_code(self, seconds):
        """The node's exit status, or None while it still runs after the given time."""
        try:
            return self.node_proc.wait(timeout=seconds)
        except subprocess.TimeoutExpired:
            return None

    def logged(self, text, seconds=3):
        def found():
            with open(self.log_path) as f:
                return text in f.read()

        return wait_for(found, seconds)

    def mock(self, path, body):
        return http("POST", self.mock_port, path, body)

    def mock_status(self):
        return http("GET", self.mock_port, "/api/v1/status")[1]

    def saved(self):
        with open(self.state_path) as f:
            return json.load(f)

    def resource(self, kind):
        """The node's only resource of a kind: source, sender, receiver and so on."""
        return http("GET", self.node_port, f"/x-nmos/node/v1.3/{kind}s")[1][0]

    def clock(self, name):
        clocks = http("GET", self.node_port, "/x-nmos/node/v1.3/self")[1]["clocks"]
        return next((clock for clock in clocks if clock["name"] == name), None)

    def connection(self, endpoint, what):
        """The IS-05 path of the sender's or the receiver's active, staged or transportfile."""
        resource_id = self.resource(endpoint)["id"]
        return f"/x-nmos/connection/v1.1/single/{endpoint}s/{resource_id}/{what}"

    def staged(self, body, endpoint="receiver"):
        return http("PATCH", self.conn_port, self.connection(endpoint, "staged"), body)

    def active(self, endpoint="receiver"):
        return http("GET", self.conn_port, self.connection(endpoint, "active"))[1]

    def transport_file(self):
        return request("GET", self.conn_port, self.connection("sender", "transportfile"))[1]

    def analog_inputs(self):
        """The IS-08 inputs that the analog output's two channels play, None for unrouted."""
        active = http("GET", self.map_port, "/x-nmos/channelmapping/v1.0/map/active")[1]
        (output,) = active["map"].values()
        return [output[channel]["input"] for channel in ("0", "1")]
