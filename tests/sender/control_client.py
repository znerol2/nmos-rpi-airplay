"""Runs the sender with a control socket and sends it commands, for the control tests."""

import contextlib
import json
import socket
import subprocess
import time


def ctl(path, command):
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(2)
        s.connect(path)
        s.sendall((command + "\n").encode())
        return json.loads(s.recv(4096))


def wait_for_listener(control, seconds=3):
    """Waits until the control socket accepts a connection: bind creates it before listen."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        with socket.socket(socket.AF_UNIX) as s:
            with contextlib.suppress(OSError):
                s.connect(control)
                return
        time.sleep(0.02)


@contextlib.contextmanager
def running(sender, tmp_path, port, *options, env=None):
    """Runs the sender towards 127.0.0.1:port and yields the path of its control socket."""
    control = str(tmp_path / "ctl")
    command = [sender, "--dest", "127.0.0.1", "--bind", "127.0.0.1", "--port", str(port)]
    command += ["--no-sap", "--control", control, "--seconds", "20", *options]
    with open(tmp_path / "sender.log", "w") as log:
        p = subprocess.Popen(command, stdin=subprocess.DEVNULL, stderr=log, env=env)
    try:
        wait_for_listener(control)
        yield control
    finally:
        p.kill()
        p.wait()


def status_when(control, ready, seconds=5):
    """Polls status until ready(status) is true or the time runs out, and returns the last one."""
    deadline = time.monotonic() + seconds
    status = ctl(control, "status")
    while not ready(status) and time.monotonic() < deadline:
        time.sleep(0.05)
        status = ctl(control, "status")
    return status
