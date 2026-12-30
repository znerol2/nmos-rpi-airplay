"""aes67-sender's control socket itself: clients that stall or split a command, and socket
paths it refuses."""

import json
import socket
import subprocess
import time

from control_client import ctl, running
from helpers import free_port
from test_smoke import sender


def test_an_idle_client_does_not_block_the_next_one(sender, tmp_path):
    with running(sender, tmp_path, free_port(socket.SOCK_DGRAM), "--idle") as control:
        with socket.socket(socket.AF_UNIX) as idle:
            idle.connect(control)
            assert ctl(control, "status")["sending"] is False


def test_a_command_in_two_pieces_is_read_whole(sender, tmp_path):
    with running(sender, tmp_path, free_port(socket.SOCK_DGRAM), "--idle") as control:
        with socket.socket(socket.AF_UNIX) as s:
            s.settimeout(2)
            s.connect(control)
            s.sendall(b"sta")
            time.sleep(0.2)
            s.sendall(b"tus\n")
            reply = json.loads(s.recv(4096))
    assert reply["sending"] is False


def refused(sender, control):
    command = [sender, "--bind", "127.0.0.1", "--no-sap", "--seconds", "2", "--control", control]
    return subprocess.run(
        command, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10
    )


def test_an_overlong_control_path_is_refused(sender, tmp_path):
    result = refused(sender, str(tmp_path / ("c" * 120)))
    assert result.returncode == 2, result.stderr
    assert "--control" in result.stderr, result.stderr


def test_a_file_at_the_control_path_is_refused_and_kept(sender, tmp_path):
    path = tmp_path / "ctl"
    path.write_text("precious")
    result = refused(sender, str(path))
    assert result.returncode == 2, result.stderr
    assert path.read_text() == "precious"
