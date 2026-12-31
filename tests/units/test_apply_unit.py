"""aes67-apply.service under systemd, with the real stamp script and a fake playbook that logs
each run. The unit runs only when what the apply reads has changed since the last good run, and a
run that fails leaves the stamp alone. It is not RemainAfterExit: the setup page reads "active"
as a run in progress and refuses a save."""

import os
import shutil

import pytest

from systemd_fakes import LOG, RELEASE, UNITS, fake_lines, show, systemctl, write
from helpers import REPO

UNIT = f"{REPO}/ansible/roles/appliance/files/aes67-apply.service"
PAGE = "/var/lib/aes67-setup"
STATE = "/var/lib/aes67-apply"
FAILS = "/etc/fakes/apply-fails"
# The stamp hashes the page's file through the apply's copy helper.
HELPER_DIR = "ansible/roles/appliance/files"
# The unit's ExecStart is replaced by this. The real unit starts ansible-playbook. systemd reads
# "%" as a specifier, so each one is doubled.
FAKE = f"""[Service]
ExecStart=
ExecStart=/bin/sh -c 'echo "$(date +%%s.%%N) apply run" >>{LOG}; [ ! -e {FAILS} ]'
"""


@pytest.fixture
def apply(units):
    shutil.copy(f"{REPO}/scripts/aes67-apply-stamp.sh", f"{RELEASE}/scripts/")
    os.makedirs(f"{RELEASE}/{HELPER_DIR}", exist_ok=True)
    shutil.copy(f"{REPO}/{HELPER_DIR}/copy-page-settings.py", f"{RELEASE}/{HELPER_DIR}/")
    shutil.copy(UNIT, "/etc/systemd/system/")
    write("/etc/systemd/system/aes67-apply.service.d/fake.conf", FAKE, 0o644)
    write(f"{PAGE}/settings.json", '{"country": "GB"}\n', 0o600)
    systemctl("daemon-reload")
    yield
    shutil.rmtree(STATE, ignore_errors=True)
    for path in (f"{PAGE}/settings.json", FAILS):
        if os.path.exists(path):
            os.unlink(path)
    systemctl("disable", "aes67-apply", check=False)
    systemctl("stop", *UNITS, check=False)
    # The setup page's tests install their own unit of this name.
    shutil.rmtree("/etc/systemd/system/aes67-apply.service.d")
    os.unlink("/etc/systemd/system/aes67-apply.service")
    systemctl("daemon-reload")
    systemctl("reset-failed", "aes67-apply", check=False)
    write(LOG, "", 0o666)


def run_apply():
    return systemctl("start", "aes67-apply", check=False)


def runs():
    return len(fake_lines("apply run"))


def test_the_apply_runs_once_and_skips_until_something_changes(apply):
    assert run_apply().returncode == 0
    assert runs() == 1
    assert run_apply().returncode == 0
    assert runs() == 1
    write(f"{PAGE}/settings.json", '{"country": "DE"}\n', 0o600)
    assert run_apply().returncode == 0
    assert runs() == 2


def test_the_unit_is_idle_when_a_run_ends_so_the_page_may_save_again(apply):
    assert run_apply().returncode == 0
    assert show("aes67-apply", "ActiveState") == "inactive"


def test_a_failed_run_leaves_no_stamp_and_the_next_start_runs_again(apply):
    assert run_apply().returncode == 0
    write(f"{PAGE}/settings.json", '{"country": "DE"}\n', 0o600)
    write(FAILS, "", 0o644)
    assert run_apply().returncode != 0
    assert show("aes67-apply", "ActiveState") == "failed"
    assert not os.path.exists(f"{STATE}/stamp")
    # Back to the settings of the last good run: the half-done changes still need undoing.
    write(f"{PAGE}/settings.json", '{"country": "GB"}\n', 0o600)
    os.unlink(FAILS)
    assert run_apply().returncode == 0
    assert runs() == 3


@pytest.mark.parametrize("fails", [True, False])
def test_the_namespace_starts_only_after_an_apply_that_succeeded(apply, fails):
    systemctl("enable", "aes67-apply")
    if fails:
        write(FAILS, "", 0o644)
    started = systemctl("start", "aes67-netns", check=False)
    assert runs() == 1
    assert (started.returncode == 0) is not fails
    assert (show("aes67-netns", "ActiveState") == "active") is not fails


def test_only_root_can_read_the_apply_stamp(apply):
    # The stamp is a hash of the page's file, and that file holds the Wi-Fi password.
    assert run_apply().returncode == 0
    info = os.stat(STATE)
    assert (info.st_uid, info.st_gid, info.st_mode & 0o7777) == (0, 0, 0o700)
