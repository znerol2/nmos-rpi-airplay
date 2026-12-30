"""The apply's stamp, which lets a run skip the apply when nothing changed since the last good
one."""

import os
import subprocess

import pytest

from helpers import REPO

STAMP = os.path.join(REPO, "scripts", "aes67-apply-stamp.sh")


class Stamp:
    """The page's folder, the serial, the boot folder, the release link and the apply's folders
    in a temporary folder, and the stamp script run against them."""

    def __init__(self, base):
        self.env = {
            "AES67_PAGE": str(base / "page"),
            "AES67_SERIAL": str(base / "serial"),
            "AES67_RESET": str(base / "boot" / "reset"),
            "AES67_RELEASE": str(base / "current"),
            "AES67_APPLY_RUN": str(base / "run"),
            "AES67_APPLY_STATE": str(base / "state"),
        }
        for name in ("page", "boot", "run", "state"):
            (base / name).mkdir()
        (base / "serial").write_text("10000000a1b2c3d4\0")
        os.symlink("releases/one", base / "current")
        self.base = base

    def run(self, command):
        env = dict(os.environ, **self.env)
        # A run that stalls ends here: timeout stops the script and what it started.
        command = ["timeout", "10", "sh", STAMP, command]
        return subprocess.run(command, env=env, capture_output=True, text=True)

    def needed(self):
        return self.run("needed").returncode == 0

    def apply_once(self):
        assert self.run("begin").returncode == 0
        assert self.run("finish").returncode == 0

    def page(self, text):
        (self.base / "page" / "settings.json").write_text(text)


@pytest.fixture
def stamp(tmp_path):
    return Stamp(tmp_path)


def test_a_board_that_never_applied_needs_the_apply(stamp):
    assert stamp.needed()


def test_a_finished_run_makes_the_next_boot_skip_the_apply(stamp):
    stamp.page('{"country": "GB"}')
    stamp.apply_once()
    assert not stamp.needed()


@pytest.mark.parametrize("change", ["settings", "password", "serial", "reset", "release"])
def test_a_change_of_what_the_apply_reads_needs_it_again(stamp, change):
    stamp.page('{"country": "GB"}')
    stamp.apply_once()
    base = stamp.base
    if change == "settings":
        stamp.page('{"country": "DE"}')
    elif change == "password":
        (base / "page" / "password").write_text("hash\n")
    elif change == "serial":
        (base / "serial").write_text("10000000ffffffff\0")
    elif change == "reset":
        (base / "boot" / "reset").write_text("")
    else:
        os.unlink(base / "current")
        os.symlink("releases/two", base / "current")
    assert stamp.needed()


def test_the_hash_of_the_start_counts_so_a_save_during_the_run_applies_again(stamp):
    stamp.page('{"country": "GB"}')
    assert stamp.run("begin").returncode == 0
    stamp.page('{"country": "DE"}')
    assert stamp.run("finish").returncode == 0
    assert stamp.needed()


def test_a_run_that_never_finished_leaves_no_stamp_so_going_back_applies_again(stamp):
    stamp.page('{"country": "GB"}')
    stamp.apply_once()
    stamp.page('{"country": "DE"}')
    assert stamp.run("begin").returncode == 0
    stamp.page('{"country": "GB"}')
    assert stamp.needed()


def test_a_settings_file_that_never_ends_doesnt_stall_the_hash(stamp):
    os.symlink("/dev/zero", stamp.base / "page" / "settings.json")
    assert stamp.run("needed").returncode == 0


def begin_hash(stamp):
    assert stamp.run("begin").returncode == 0
    return (stamp.base / "run" / "hash").read_text()


def test_a_pipe_never_blocks_the_hash(stamp):
    os.mkfifo(stamp.base / "page" / "settings.json")
    assert stamp.run("needed").returncode == 0


@pytest.mark.parametrize("kind", ["link", "large"])
def test_a_link_or_a_large_file_is_refused_without_being_read(stamp, kind):
    settings = stamp.base / "page" / "settings.json"
    target = stamp.base / "elsewhere.json" if kind == "link" else settings
    if kind == "link":
        os.symlink(target, settings)
    hashes = set()
    for country in ("GB", "DE"):
        target.write_text(f'{{"country": "{country}"}}' + (" " * 70000 if kind == "large" else ""))
        hashes.add(begin_hash(stamp))
    assert len(hashes) == 1
