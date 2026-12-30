"""sdp_check.py, identity_check.py and tone_analysis.py."""

import os

import pytest

import acceptance
import board
import identity_check
import sdp_check
from acceptance_fixtures import TOOLS, failed_run, ok_run

CLEAN_SDP = "\r\n".join(
    [
        "v=0",
        "o=- 1 1 IN IP4 192.0.2.10",
        "s=rpi-airplay-abc123",
        "a=recvonly",
        "t=0 0",
        "m=audio 5004 RTP/AVP 97",
        "c=IN IP4 239.2.21.1/32",
        "a=source-filter: incl IN IP4 239.2.21.1 192.0.2.10",
        "a=rtpmap:97 L24/48000/2",
        "a=ptime:0.125",
        "a=ts-refclk:ptp=IEEE1588-2008:00-11-22-FF-FE-33-44-55:127",
        "a=mediaclk:direct=0",
        "",
    ]
)


def test_a_clean_sdp_passes_and_a_broken_rule_fails():
    assert sdp_check.judge(CLEAN_SDP).status == "PASS"
    assert sdp_check.judge(CLEAN_SDP.replace("a=ptime:0.125\r\n", "")).status == "FAIL"


def test_an_empty_or_unreadable_sdp_is_invalid():
    assert sdp_check.judge("\n").status == "INVALID"
    v = sdp_check.judge_source("/no/such/file.sdp")
    assert v.status == "INVALID" and "/no/such/file.sdp" in v.invalid[0]


def test_an_ssh_failure_is_reported_by_host_and_command():
    with pytest.raises(board.EvidenceError) as error:
        identity_check.read_ssh(
            "192.0.2.1", "cat /etc/aes67-gateway/identity_check.env", failed_run()
        )
    assert "192.0.2.1" in str(error.value) and "identity_check.env" in str(error.value)
    assert identity_check.read_ssh("192.0.2.1", "hostname", ok_run("a\n")) == "a\n"


def test_the_identity_verdict_names_the_place_that_differs_or_the_read_that_failed():
    assert identity_check.judge([("host name", "a", "a")]).status == "PASS"
    v = identity_check.judge([("host name", "a", "a"), ("AirPlay name", "b", "a")])
    assert v.status == "FAIL" and "AirPlay name" in v.failed[0]
    assert identity_check.judge([], unread="ssh to 192.0.2.1 failed").status == "INVALID"


def test_tone_analysis_is_an_executable_script():
    path = os.path.join(TOOLS, "tone_analysis.py")
    assert open(path).readline().startswith("#!")
    assert os.access(path, os.X_OK)
