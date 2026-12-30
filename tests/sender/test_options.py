"""aes67-sender refuses unusable options at start, with exit status 2 and a reason."""

import subprocess

import pytest

from test_smoke import sender  # noqa: F401 (sender is a fixture)

BASE = ["--bind", "127.0.0.1", "--no-sap", "--seconds", "1"]


def run(sender, *options):
    return subprocess.run(
        [sender, *BASE, *options],
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=10,
    )


@pytest.mark.parametrize(
    "option",
    [
        ("--port", "abc"),
        ("--port", "5004x"),
        ("--port", ""),
        ("--port", "0"),
        ("--port", "70000"),
        ("--utc", "-1"),
        ("--utc", "1e2"),
        ("--ptime-us", "1000x"),
        ("--fifo", "high"),
        ("--target-ms", "12abc"),
        ("--target-ms", "nan"),
        ("--target-ms", "inf"),
        ("--target-ms", "1e999"),
        ("--target-ms", "0"),
        ("--high-ms", "20"),
        ("--high-ms", "9000"),
        ("--seconds", "-1"),
        ("--seconds", "soon"),
        ("--dest", "not-an-address"),
        ("--group", "not-an-address"),
    ],
    ids=lambda option: " ".join(option),
)
def test_malformed_option_is_refused(sender, option):
    result = run(sender, *option)
    assert result.returncode == 2, result.stderr
    assert option[0] in result.stderr, result.stderr


@pytest.mark.parametrize("option", ["--name", "--group", "--gm"])
def test_option_too_long_for_the_sdp_is_refused(sender, option):
    value = "239.1.1.1" if option == "--group" else "x"
    result = run(sender, option, value * 2000 if option != "--group" else "239.1.1." + "1" * 2000)
    assert result.returncode == 2, result.stderr
    assert "SDP" in result.stderr or option in result.stderr, result.stderr


def test_longest_fitting_name_is_accepted(sender):
    assert run(sender, "--name", "x" * 400).returncode == 0


# 192.0.2.1 is a documentation address that no interface here has, and 0.0.0.0 is no single one.
@pytest.mark.parametrize("address", ["192.0.2.1", "0.0.0.0"])
def test_unusable_interface_address_stops_the_sender(sender, address):
    command = [sender, "--bind", address, "--no-sap", "--seconds", "1"]
    result = subprocess.run(
        command, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=10
    )
    assert result.returncode == 2, result.stderr
    assert "interface address" in result.stderr, result.stderr
