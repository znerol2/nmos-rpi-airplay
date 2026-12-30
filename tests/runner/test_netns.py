"""scripts/aes67-ptp-run.sh up on a board without the namespace, as at every boot."""

import os
import subprocess

from helpers import REPO
from release import DHCP_IDENTITY, IDENTITY

# Like the real ip, the fake fails to delete a namespace or a link that doesn't exist.
FAKE_IP = """#!/bin/sh
echo "$*" >> "$(dirname "$0")/calls.log"
case "$*" in "netns del "* | "link del "*) exit 1 ;; esac
"""


def up(tmp_path, identity):
    """Runs `up` against the fake ip and returns the exit status, the message and the calls."""
    os.makedirs("/etc/aes67-gateway", exist_ok=True)
    with open("/etc/aes67-gateway/identity.env", "w") as f:
        f.write(identity)
    (tmp_path / "ip").write_text(FAKE_IP)
    (tmp_path / "ip").chmod(0o755)
    env = dict(os.environ, PATH=f"{tmp_path}:{os.environ['PATH']}")
    script = os.path.join(REPO, "scripts", "aes67-ptp-run.sh")
    p = subprocess.run(["sh", script, "up"], env=env, capture_output=True, text=True)
    calls = (tmp_path / "calls.log").read_text().splitlines() if p.returncode == 0 else []
    return p.returncode, p.stderr, calls


def test_up_creates_the_namespace_when_there_is_none(tmp_path):
    status, message, calls = up(tmp_path, IDENTITY)
    assert status == 0, message
    assert "netns add aes67-mv" in calls
    assert "-n aes67-mv route add default via 192.0.2.254 dev ptpmv0" in calls


def test_up_in_dhcp_mode_adds_no_address_and_no_route_without_a_lease(tmp_path):
    status, message, calls = up(tmp_path, DHCP_IDENTITY)
    assert status == 0, message
    assert "netns add aes67-mv" in calls
    assert [c for c in calls if " addr add " in c] == [
        "-n aes67-mv addr add 169.254.77.1/16 dev ptpmv0 scope link"
    ]
    assert not [c for c in calls if " route add default" in c]
