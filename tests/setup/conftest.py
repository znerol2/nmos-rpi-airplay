"""Starts the setup page in this process on loopback, with a temporary state folder, a fake
uptime file, a fake model and manifest, and a fake systemctl that records its calls. Requests name
the access point's address in Host, as a phone does."""

import os
import socket
import sys
import threading

import pytest

from gateway_client import MANIFEST, MODEL, Gateway
from helpers import REPO

sys.path.insert(0, os.path.join(REPO, "setup"))

import apply_state
import server
import sessions

# Records each call and answers show with the files "state" and "changed". By default the unit
# last changed state later than any start, so a start counts as taken up at once.
FAKE_SYSTEMCTL = """#!/bin/sh
dir=$(dirname "$0")
echo "$*" >>"$dir/calls"
if [ "$1" = show ]; then
  echo "ActiveState=$(cat "$dir/state" 2>/dev/null || echo inactive)"
  echo "StateChangeTimestampMonotonic=$(cat "$dir/changed" 2>/dev/null || echo 999999999999999)"
fi
case "$*" in
  *start*) if [ -e "$dir/refuse" ]; then echo "Failed to start the unit." >&2; exit 1; fi ;;
esac
"""


class Clock:
    """Stands in for the page's clocks, so that a test can move time on."""

    def __init__(self):
        self.seconds = 1000.0

    def __call__(self):
        return self.seconds

    def advance(self, minutes):
        self.seconds += minutes * 60


@pytest.fixture
def clock(monkeypatch):
    fake = Clock()
    monkeypatch.setattr(sessions, "now", fake)
    monkeypatch.setattr(apply_state, "now", fake)
    return fake


def fake_systemctl(tmp_path, monkeypatch):
    """The folder of the fake systemctl, put first on the path."""
    bin_folder = tmp_path / "bin"
    bin_folder.mkdir()
    fake = bin_folder / "systemctl"
    fake.write_text(FAKE_SYSTEMCTL)
    fake.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_folder}:{os.environ['PATH']}")
    return bin_folder


def forget_apply_state(monkeypatch):
    """The apply state lives as long as the page, so each test starts with none."""
    monkeypatch.setattr(apply_state, "last_start", None)
    monkeypatch.setattr(apply_state, "last_answer", None)
    monkeypatch.setattr(apply_state, "start_refused", False)


def write_files(tmp_path, model, manifest):
    """The model and manifest files. None leaves that file out."""
    model_path = tmp_path / "model"
    manifest_path = tmp_path / "manifest.json"
    for path, content in ((model_path, model), (manifest_path, manifest)):
        if content is not None:
            path.write_bytes(content if isinstance(content, bytes) else content.encode())
    return str(model_path), str(manifest_path)


@pytest.fixture
def start_gateway(tmp_path, monkeypatch):
    """Starts a page with the given model and manifest contents. None leaves that file out. With
    storage_failed, the boot's flag of a data partition that didn't mount holds that text, and
    with reset_waiting, a reset file is on the boot partition."""
    folder = tmp_path / "state"
    folder.mkdir(mode=0o700)
    bin_folder = fake_systemctl(tmp_path, monkeypatch)
    forget_apply_state(monkeypatch)
    started = []

    def start(model=MODEL, manifest=MANIFEST, storage_failed=False, reset_waiting=False):
        model_path, manifest_path = write_files(tmp_path, model, manifest)
        storage_flag = tmp_path / "aes67-data-failed"
        if storage_failed:
            storage_flag.write_text(storage_failed)
        reset_file = tmp_path / "reset"
        if reset_waiting:
            reset_file.write_text("")
        listener = socket.create_server(("127.0.0.1", 0))
        paths = (str(tmp_path / "uptime"), model_path, manifest_path, str(tmp_path / "status.json"))
        gw = Gateway(listener.getsockname()[1], str(folder), str(bin_folder), *paths)
        gw.set_uptime(60)
        httpd = server.SetupServer(
            listener, gw.folder, *paths, storage_flag=str(storage_flag), reset_file=str(reset_file)
        )
        gw.sessions = httpd.sessions
        thread = threading.Thread(target=httpd.serve_forever, kwargs={"poll_interval": 0.05})
        thread.start()
        started.append((httpd, thread))
        return gw

    yield start
    for httpd, thread in started:
        httpd.shutdown()
        httpd.server_close()
        thread.join()


@pytest.fixture
def gateway(start_gateway):
    return start_gateway()
