#!/usr/bin/env python3
"""Serves the gateway's setup page on the socket that systemd passes for the Wi-Fi access point.

Before setup, the page shows the setup form. After setup, it shows the settings to a browser that
logged in with the page password. This file guards the HTTP boundary; routes.py picks the reply.
"""

import http.server
import os
import socket
import socketserver
import sys
import threading
import urllib.parse

import page
import routes
import sessions
import storage
import store

MAX_BODY = 16 * 1024
CONTENT_TYPE = "text/html; charset=utf-8"
SECURITY_HEADERS = {
    "Cache-Control": "no-store",
    # The page has no scripts, posts only to itself and is never shown inside another page.
    "Content-Security-Policy": (
        "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
}
MODEL = "/proc/device-tree/model"
MANIFEST = "/opt/aes67-gateway/current/manifest.json"
STATUS = "/run/aes67-status/status.json"
STORAGE_FLAG = "/run/aes67-data-failed"
RESET_FILE = "/boot/firmware/reset"


class SetupServer(http.server.ThreadingHTTPServer):
    def __init__(
        self,
        listener,
        folder,
        uptime_path,
        model_path=MODEL,
        manifest_path=MANIFEST,
        status_path=STATUS,
        storage_flag=STORAGE_FLAG,
        reset_file=RESET_FILE,
    ):
        # The listening socket comes from systemd. The server makes no socket of its own, which the
        # unit wouldn't allow: it may open only AF_UNIX sockets, for D-Bus.
        socketserver.BaseServer.__init__(self, listener.getsockname()[:2], SetupHandler)
        self.socket = listener
        self.folder = folder
        self.uptime_path = uptime_path
        self.status_path = status_path
        page.read_model_line(model_path, manifest_path)
        storage.flag_path, storage.reset_path = storage_flag, reset_file
        self.sessions = sessions.Sessions()
        self.change_lock = threading.Lock()


class SetupHandler(http.server.BaseHTTPRequestHandler):
    # A client that sends nothing holds its own thread only this long.
    timeout = 10
    # The standard library's own error pages, such as 400 and 501, get the page's type too.
    error_content_type = CONTENT_TYPE

    def do_GET(self):
        if self.answered_foreign_host():
            return
        route = routes.route_for(routes.GET, self.path)
        if route is None:
            return self.send_page(404, page.not_found())
        self.send_page(*route(self))

    do_HEAD = do_GET

    def do_POST(self):
        if self.answered_foreign_host():
            return
        route = routes.POST.get(self.path)
        if route is None:
            return self.send_page(404, page.not_found())
        if not self.is_same_origin():
            return self.refuse(403, "Post from this page only.")
        fields = self.read_form()
        if fields is None:
            return
        self.send_page(*route(self, fields))

    def answered_foreign_host(self):
        """Answers a request for any name but the gateway's own. Before setup, DNS points every
        name here, and phones show the page when their captive portal probe gets a redirect.
        After setup, a 404 tells them there's no internet here, and it refuses the requests of a
        DNS rebinding attack."""
        host = self.headers.get("Host", "").partition(":")[0].lower()
        # The host name may change after the page starts, so it's read at each request.
        name = socket.gethostname().lower()
        if host in {page.GATEWAY_ADDRESS, page.PAGE_NAME, name, f"{name}.local"}:
            return False
        if store.is_set_up(self.server.folder):
            self.send_page(404, page.not_found())
        else:
            self.send_page(302, "", {"Location": f"http://{page.GATEWAY_ADDRESS}/"})
        return True

    def is_same_origin(self):
        """A browser sends Origin with a form post. A few send only Referer."""
        own = f"http://{self.headers.get('Host')}"
        origin = self.headers.get("Origin")
        if origin is not None:
            return origin == own
        return self.headers.get("Referer", "").startswith(own + "/")

    def read_form(self):
        """The posted fields, or None once an error is sent. A long body isn't read at all."""
        length = self.headers.get("Content-Length", "")
        if not length.isdecimal():
            return self.refuse(411, "The post has no length.")
        if int(length) > MAX_BODY:
            return self.refuse(413, "The post is too long.")
        body = self.rfile.read(int(length))
        try:
            pairs = urllib.parse.parse_qsl(
                body.decode("ascii"), keep_blank_values=True, max_num_fields=50, errors="strict"
            )
        except ValueError:
            return self.refuse(400, "The post isn't a form.")
        return dict(pairs)

    def refuse(self, status, text):
        self.send_page(status, page.message_page("Refused", text))

    def send_page(self, status, html, headers=None):
        body = html.encode()
        self.send_response(status)
        for name, value in {"Content-Type": CONTENT_TYPE, **(headers or {})}.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def end_headers(self):
        """Every response gets these, the standard library's own errors included."""
        for name, value in SECURITY_HEADERS.items():
            self.send_header(name, value)
        super().end_headers()


def main():
    if os.environ.get("LISTEN_FDS") != "1":
        sys.exit("Start the setup page through aes67-setup.socket, which passes it the socket.")
    # systemd passes its listening socket as file descriptor 3.
    listener = socket.socket(fileno=3)
    SetupServer(listener, os.environ["STATE_DIRECTORY"], "/proc/uptime").serve_forever()


if __name__ == "__main__":
    main()
