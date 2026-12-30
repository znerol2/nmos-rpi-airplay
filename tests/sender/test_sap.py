"""aes67-sender's SAP announcement: the SDP names a PTP clock only when it was given one."""

import socket
import subprocess

import pytest

import rtpcap
from helpers import free_port
from test_smoke import sender  # noqa: F401 (sender is a fixture)

SAP_GROUP, SAP_PORT = "239.255.255.255", 9875
CLOCK = "02-00-00-FF-FE-00-00-01:127"


def first_announcement(sender, tmp_path, *options):
    """The SDP of the first SAP announcement, sent while the --locked-file file exists."""
    locked = tmp_path / "locked"
    locked.touch()
    listen = rtpcap.open_socket(SAP_PORT, group=SAP_GROUP)
    listen.settimeout(3)
    port = str(free_port(socket.SOCK_DGRAM))
    command = [sender, "--dest", "127.0.0.1", "--bind", "127.0.0.1", "--port", port]
    command += ["--locked-file", str(locked), "--seconds", "2", *options]
    p = subprocess.Popen(command, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        data, _ = listen.recvfrom(2048)
    finally:
        p.kill()
        p.wait()
        listen.close()
    return data[24:].decode()  # after the SAP header and "application/sdp"


@pytest.mark.parametrize(
    "options, named", [((), False), (("--gm", CLOCK), True)], ids=["no --gm", "--gm"]
)
def test_the_sdp_names_a_clock_only_when_given_one(sender, tmp_path, options, named):
    sdp = first_announcement(sender, tmp_path, *options)
    assert sdp.startswith("v=0"), sdp
    assert ("a=ts-refclk" in sdp) == named, sdp
    assert not named or f"a=ts-refclk:ptp=IEEE1588-2008:{CLOCK}\r\n" in sdp, sdp
