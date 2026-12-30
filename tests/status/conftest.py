"""Starts the fake adapter on loopback and puts the fake programs first on the path."""

import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from fake_gateway import Gateway


@pytest.fixture
def gateway(tmp_path, monkeypatch):
    gateway = Gateway(tmp_path)
    monkeypatch.setenv("PATH", f"{tmp_path}/bin:{os.environ['PATH']}")

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            body = json.dumps(gateway.adapter).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    gateway.url = f"http://127.0.0.1:{server.server_address[1]}/api/v1/status"
    yield gateway
    server.shutdown()
    server.server_close()
