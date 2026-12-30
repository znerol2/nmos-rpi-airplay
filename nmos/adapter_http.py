"""The adapter's HTTP server: GET /api/v1/status and PATCH /api/v1/sender, /receiver and /route."""

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from adapter_state import args, change_lock, log
from adapter_status import status
from route import patch_route
from rx_process import patch_receiver
from sender_control import patch_sender

PATCHES = {
    "/api/v1/sender": patch_sender,
    "/api/v1/receiver": patch_receiver,
    "/api/v1/route": patch_route,
}


MAX_BODY = 64 * 1024


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    timeout = 5

    def log_message(self, fmt, *a):
        log(f"{self.command} {self.path} -> {fmt % a if a else ''}")

    def reply(self, code, obj, close=False):
        data = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        if close:
            self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        error = self.framing_error()
        if error or self.length:
            return self.refuse(400, error or "a GET request has no body")
        if self.path == "/api/v1/status":
            return self.reply(200, status())
        self.reply(404, {"error": "not found"})

    def body_length(self):
        """The Content-Length as a whole number, or None when it is not one. A number too long
        for int() is not one either."""
        text = self.headers.get("Content-Length") or "0"
        try:
            return int(text) if text.isascii() and text.isdigit() else None
        except ValueError:
            return None

    def framing_error(self):
        """Why the body's length is unknown, or None. Sets self.length."""
        self.length = self.body_length()
        if "Transfer-Encoding" in self.headers:
            return "Transfer-Encoding is not supported; send a Content-Length"
        if self.length is None:
            return "Content-Length is not a whole number"
        return None

    def read_body(self):
        try:
            return json.loads(self.rfile.read(self.length) or b"{}")
        except (ValueError, OSError):
            return None

    def refuse(self, code, message):
        """Answers a request whose body was not read, and ends the connection, so those bytes
        are not taken as the next request."""
        self.close_connection = True
        self.reply(code, {"error": message}, close=True)

    def do_PATCH(self):
        error = self.framing_error()
        if error:
            return self.refuse(400, error)
        if self.length > MAX_BODY:
            return self.refuse(413, f"the body is over {MAX_BODY} bytes")
        body = self.read_body()
        if not isinstance(body, dict):
            return self.reply(400, {"error": "body is not a JSON object"})
        patch = PATCHES.get(self.path)
        if not patch:
            return self.reply(404, {"error": "not found"})
        with change_lock:
            code, obj = patch(body)
        log(f"PATCH {self.path} {json.dumps(body)[:120]} => {code} {json.dumps(obj)[:120]}")
        self.reply(code, obj)


def serve():
    ThreadingHTTPServer((args.bind, args.port), Handler).serve_forever()
