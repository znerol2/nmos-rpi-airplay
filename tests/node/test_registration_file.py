"""The file in which the node keeps the registry it is registered with, for the settings page."""

import http.server
import json
import os
import stat
import threading

import pytest

from gateway import wait_for
from helpers import free_port


class Registry(http.server.BaseHTTPRequestHandler):
    """A registry that accepts every registration, update and heartbeat. The node expects 201 for
    a resource's first registration and 200 for each later one."""

    def do_POST(self):
        status = 200
        if self.path.endswith("/resource"):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            resource_id = json.loads(body)["data"]["id"]
            status = 200 if resource_id in self.server.resource_ids else 201
            self.server.resource_ids.add(resource_id)
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", "2")
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, *args):
        pass


@pytest.fixture
def registry_port():
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Registry)
    server.resource_ids = set()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server.server_address[1]
    server.shutdown()
    server.server_close()


def launch_with_registry(launch, port):
    gateway = launch(settings={"registry_address": "127.0.0.1", "registration_port": port})
    path = gateway.registration_path

    def contents():
        with open(path) as f:
            return f.read()

    return path, contents


def test_an_unreachable_registry_leaves_an_empty_line(launch):
    path, contents = launch_with_registry(launch, free_port())
    assert contents() == "\n"
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o644
    assert not os.path.exists(path + ".tmp")


def test_a_registry_that_accepts_the_node_is_written(launch, registry_port):
    path, contents = launch_with_registry(launch, registry_port)
    uri = f"http://127.0.0.1:{registry_port}/x-nmos/registration/v1.3\n"
    assert wait_for(lambda: contents() == uri, 30), contents()
    assert not os.path.exists(path + ".tmp")
