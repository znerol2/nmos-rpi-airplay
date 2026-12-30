"""The PTP domain setting reaches ptp4l and the clock stamp check, from a fake release with the
repository's scripts and a fake ptp4l and pmc."""

import json
import os
import shutil
import subprocess

import pytest

from helpers import REPO

CONFIG = "/etc/aes67-gateway"
SCRIPTS = (
    "aes67-ptp-start.sh",
    "aes67-clock-stamp.sh",
    "aes67-settings.py",
    "aes67_identity.py",
    "aes67-ptp4l.conf",
)
# The fake ptp4l logs its arguments. The fake pmc logs them too, and answers only on domain 0, as
# ptp4l does when it runs on that domain.
PTP4L = '#!/bin/sh\necho "$*" >> "$(dirname "$0")/../../../calls.log"\n'
PMC = """#!/bin/sh
echo "$*" >> "$(dirname "$0")/../../../calls.log"
case " $* " in *" -d 0 "*) printf 'portState SLAVE\\nmaster_offset 120\\n' ;; esac
"""


@pytest.fixture
def release(tmp_path):
    for name, body in (("ptp4l", PTP4L), ("pmc", PMC)):
        path = tmp_path / "root" / "usr" / "sbin" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body)
        path.chmod(0o755)
    # Copies, not a link: the scripts find the programs from their own folder.
    (tmp_path / "scripts").mkdir()
    for name in SCRIPTS:
        shutil.copy(os.path.join(REPO, "scripts", name), tmp_path / "scripts")
    os.makedirs(CONFIG, exist_ok=True)
    return tmp_path


def run(release, script, settings):
    with open(f"{CONFIG}/settings.json", "w") as f:
        json.dump(settings, f)
    p = subprocess.run(
        ["sh", str(release / "scripts" / script)], capture_output=True, text=True, timeout=30
    )
    calls = release / "calls.log"
    return p.returncode, p.stderr, calls.read_text() if calls.exists() else ""


@pytest.mark.parametrize("settings, domain", [({}, "127"), ({"aes67_ptp_domain": 5}, "5")])
def test_ptp4l_starts_on_the_domain_setting(release, settings, domain):
    status, message, calls = run(release, "aes67-ptp-start.sh", settings)
    assert status == 0, message
    assert f"--domainNumber {domain}" in calls
    assert "-i ptpmv0" in calls


def test_ptp4l_does_not_start_on_a_domain_it_cant_use(release):
    status, message, calls = run(release, "aes67-ptp-start.sh", {"aes67_ptp_domain": 200})
    assert status == 2
    assert "aes67_ptp_domain is 200" in message
    assert calls == ""


def test_the_clock_stamp_asks_ptp4l_on_the_domain_setting(release):
    status, message, calls = run(release, "aes67-clock-stamp.sh", {"aes67_ptp_domain": 0})
    assert status == 0, message
    assert " -d 0 " in calls
