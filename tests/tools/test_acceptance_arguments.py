"""A wrong argument or a missing setting ends a tool with INVALID before it touches a board."""

import os
import subprocess
import sys

import pytest

from acceptance_fixtures import TOOLS

CONNECT = dict(AIRPLAY_CONNECT="true", AIRPLAY_DISCONNECT="true")
STREAM = dict(EXPECT_GROUP="239.2.21.1", EXPECT_PORT="5004", RECEIVER_RESTART="true")
SETTINGS = ("AIRPLAY_", "EXPECT_", "AES67_", "RECEIVER_RESTART")


def start(tmp_path, argv, settings):
    """Runs a tool with a fake ssh that records whether it ran. Returns the result and that."""
    called = tmp_path / "ssh-called"
    fake_ssh = tmp_path / "ssh"
    fake_ssh.write_text(f"#!/bin/sh\ntouch {called}\nexit 255\n")
    fake_ssh.chmod(0o755)
    env = {k: v for k, v in os.environ.items() if not k.startswith(SETTINGS)}
    env.update(settings, PI_HOST="192.0.2.1", PATH=f"{tmp_path}{os.pathsep}{env['PATH']}")
    script = os.path.join(TOOLS, argv[0])
    done = subprocess.run(
        [sys.executable, "-I", script, *argv[1:]], input="", capture_output=True, text=True, env=env
    )
    return done, called


@pytest.mark.parametrize(
    "argv, settings",
    [
        (["buffer_floor.py", "label", "keep", "0"], {}),
        (["buffer_floor.py", "label", "keep", "301"], {}),
        (["stress.py", "mix", "pinon", "0", "tag"], {}),
        (["stress.py", "mix", "pinmaybe", "1", "tag"], {}),
        (["ptp_restart_check.py", "0"], {}),
        (["connect_cycles.py", "0"], CONNECT),
        (["connect_cycles.py", "1"], {}),
        (["connect_under_load.py", "0"], CONNECT),
        (["buffer_floor.py", "label", "keep", "60"], {}),
        (["buffer_floor.py", "label", "keep", "20"], STREAM),
        (["buffer_floor.py", "label", "keep", "60"], dict(STREAM, AES67_LIMITS="[]")),
        (
            ["buffer_floor.py", "label", "keep", "60"],
            dict(STREAM, AES67_LIMITS='{"max_under": "x"}'),
        ),
        (
            ["buffer_floor.py", "label", "keep", "60"],
            dict(STREAM, AES67_LIMITS='{"max_under": NaN}'),
        ),
        (["connect_cycles.py", "1"], CONNECT),
        (["connect_under_load.py", "1"], CONNECT),
    ],
    ids=[
        "floor zero seconds",
        "floor over 300 s",
        "stress zero rounds",
        "stress unknown config",
        "ptp zero restarts",
        "cycles zero cycles",
        "cycles without a connect command",
        "load connect zero rounds",
        "floor without the stream settings",
        "floor without a steady window",
        "limits that are not an object",
        "a limit that is not a number",
        "a limit that is not finite",
        "cycles without the stream settings",
        "load connect without the stream settings",
    ],
)
def test_a_wrong_start_is_invalid_and_runs_no_ssh(tmp_path, argv, settings):
    done, called = start(tmp_path, argv, settings)
    assert done.returncode == 2, done.stdout + done.stderr
    assert done.stdout.strip().splitlines()[-1].startswith("RESULT INVALID")
    assert not called.exists()


@pytest.mark.parametrize(
    "argv",
    [["buffer_floor.py", "label", "keep", "60"], ["stress.py", "mix", "pinon", "1", "tag"]],
    ids=["floor", "stress"],
)
def test_a_missing_receiver_restart_command_is_named_before_any_ssh(tmp_path, argv):
    stream = dict(EXPECT_GROUP="239.2.21.1", EXPECT_PORT="5004")
    done, called = start(tmp_path, argv, stream)
    assert done.returncode == 2, done.stdout + done.stderr
    assert "set RECEIVER_RESTART" in done.stdout
    assert not called.exists()
