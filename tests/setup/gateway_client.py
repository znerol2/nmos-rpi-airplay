"""A client for the setup page that the tests start: its addresses and passwords, a valid setup
form, and a Gateway that sends requests and reads what the page left behind."""

import base64
import http.client
import json
import os
import socket
import time
import urllib.parse

from helpers import REPO

STATUS_EXAMPLE = os.path.join(REPO, "tests", "fixtures", "status.json")
GATEWAY = "10.42.0.1"
PAGE_PASSWORD = "page-secret-42"
AP_PASSWORD = "wifi-secret-42"
MODEL = b"Raspberry Pi 3 Model B Rev 1.2\0"
MANIFEST = '{"version": "1.4.0", "source_commit": "' + "ab" * 20 + '"}'


def ed25519_key(comment="owner@laptop"):
    """A public key line in the OpenSSH format, with a key blob of the right shape."""
    name = b"ssh-ed25519"
    blob = len(name).to_bytes(4, "big") + name + (32).to_bytes(4, "big") + bytes(32)
    return f"ssh-ed25519 {base64.b64encode(blob).decode()} {comment}"


def setup_fields(**changes):
    """A valid setup form. A change to None leaves that field out."""
    fields = {
        "country": "GB",
        "ap_password": AP_PASSWORD,
        "address": "static",
        "ip": "192.0.2.10",
        "router": "192.0.2.1",
        "page_password": PAGE_PASSWORD,
        "airplay_name": "Studio speakers",
        "ptp_domain": "127",
        "ptime_us": "1000",
        "clock_mode": "strict",
        "ssh_key": ed25519_key(),
    }
    fields.update(changes)
    return {key: value for key, value in fields.items() if value is not None}


class Response:
    def __init__(self, response):
        self.status = response.status
        self.headers = response.headers
        self.text = response.read().decode()


class Gateway:
    def __init__(self, port, folder, bin_folder, uptime, model, manifest, status):
        self.port = port
        self.folder = folder
        self.bin_folder = bin_folder
        self.uptime = uptime
        self.model = model
        self.manifest = manifest
        self.status = status

    def request(self, method, path, body=None, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        conn.request(method, path, body, {"Host": GATEWAY, **(headers or {})})
        response = Response(conn.getresponse())
        conn.close()
        return response

    def send_raw(self, request):
        """The status line and headers of the reply to a request sent byte for byte, for the
        requests http.client won't send."""
        with socket.create_connection(("127.0.0.1", self.port), timeout=5) as client:
            client.sendall(request.encode())
            reply = b""
            while chunk := client.recv(4096):
                reply += chunk
        status_line, *lines = reply.decode("latin-1").split("\r\n\r\n")[0].split("\r\n")
        return status_line, dict(line.split(": ", 1) for line in lines)

    def get(self, path="/", cookie=None, host=GATEWAY):
        headers = {"Host": host}
        if cookie:
            headers["Cookie"] = cookie
        return self.request("GET", path, headers=headers)

    def post(self, path, fields, cookie=None, origin=f"http://{GATEWAY}", headers=None):
        all_headers = {"Content-Type": "application/x-www-form-urlencoded"}
        if origin:
            all_headers["Origin"] = origin
        if cookie:
            all_headers["Cookie"] = cookie
        all_headers.update(headers or {})
        return self.request("POST", path, urllib.parse.urlencode(fields), all_headers)

    def all_calls(self):
        path = os.path.join(self.bin_folder, "calls")
        if not os.path.exists(path):
            return []
        with open(path) as f:
            return f.read().splitlines()

    def calls(self):
        """The calls that change something, without those that read the apply state."""
        return [call for call in self.all_calls() if not call.startswith("show")]

    def refuse_starts(self, error="Failed to start the unit."):
        """Makes systemctl refuse each start with this error, or no longer, without one."""
        path = os.path.join(self.bin_folder, "refuse")
        if error:
            with open(path, "w") as f:
                f.write(error + "\n")
        elif os.path.exists(path):
            os.remove(path)

    def set_apply_state(self, state, changed_us=None):
        """The unit's state and, if given, when it last changed, in µs of the monotonic clock."""
        with open(os.path.join(self.bin_folder, "state"), "w") as f:
            f.write(state + "\n")
        if changed_us is not None:
            with open(os.path.join(self.bin_folder, "changed"), "w") as f:
                f.write(f"{changed_us}\n")

    def write_status(self, age=0, **changes):
        """Writes the status file from the shared example, written age seconds ago. A change that
        is a dict updates that object of the example; any other value replaces the key."""
        with open(STATUS_EXAMPLE) as f:
            status = json.load(f)
        status["written_boottime_s"] = time.clock_gettime(time.CLOCK_BOOTTIME) - age
        for key, value in changes.items():
            if isinstance(value, dict):
                status[key].update(value)
            else:
                status[key] = value
        self.write_status_text(json.dumps(status))

    def write_status_text(self, text):
        with open(self.status, "w") as f:
            f.write(text)

    def set_uptime(self, seconds):
        with open(self.uptime, "w") as f:
            f.write(f"{seconds:.2f} 100.00\n")

    def files(self):
        return sorted(os.listdir(self.folder))

    def read(self, name):
        with open(os.path.join(self.folder, name)) as f:
            return f.read()

    def set_up(self, **changes):
        response = self.post("/setup", setup_fields(**changes))
        assert response.status == 200, response.text
        return response

    def log_in(self, password=PAGE_PASSWORD):
        response = self.post("/login", {"password": password})
        assert response.status == 303, response.text
        return response.headers["Set-Cookie"].split(";")[0]
