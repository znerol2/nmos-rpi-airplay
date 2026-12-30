"""copy-page-settings.py, which root runs on the file the setup page's user may swap at any time:
a link, a pipe and a huge file are refused without waiting."""

import os
import subprocess

import pytest

from helpers import REPO

HELPER = os.path.join(REPO, "ansible", "roles", "appliance", "files", "copy-page-settings.py")


def copy(source, destination):
    command = ["python3", "-I", HELPER, str(source), str(destination)]
    return subprocess.run(command, capture_output=True, text=True, timeout=10)


def test_a_regular_file_is_copied_for_root_alone(tmp_path):
    (tmp_path / "settings.json").write_text('{"a": 1}')
    p = copy(tmp_path / "settings.json", tmp_path / "page.json")
    assert (p.returncode, p.stdout) == (0, "copied\n")
    assert (tmp_path / "page.json").read_text() == '{"a": 1}'
    assert oct(os.stat(tmp_path / "page.json").st_mode & 0o777) == "0o600"
    assert os.listdir(tmp_path) == ["page.json", "settings.json"]


def test_a_missing_file_leaves_no_copy(tmp_path):
    (tmp_path / "page.json").write_text("old")
    p = copy(tmp_path / "settings.json", tmp_path / "page.json")
    assert (p.returncode, p.stdout) == (0, "absent\n")
    assert not (tmp_path / "page.json").exists()


def make_link(path):
    (path.parent / "other.json").write_text("{}")
    path.symlink_to(path.parent / "other.json")


def make_pipe(path):
    os.mkfifo(path)


def make_huge(path):
    path.write_text(" " * 70_000)


@pytest.mark.parametrize("damage", [make_link, make_pipe, make_huge])
def test_a_link_a_pipe_and_a_huge_file_are_refused_without_blocking(tmp_path, damage):
    damage(tmp_path / "settings.json")
    p = copy(tmp_path / "settings.json", tmp_path / "page.json")
    assert p.returncode != 0
    assert "isn't a regular file under 64 KiB" in p.stderr
    assert not (tmp_path / "page.json").exists()
