"""ansible/files/check-release.py on an unpacked release whose files root may not trust."""

import hashlib
import json
import os
import subprocess

from helpers import REPO

CHECK = os.path.join(REPO, "ansible", "files", "check-release.py")


def check(release):
    p = subprocess.run(["python3", "-I", CHECK, release], capture_output=True, text=True)
    return p.returncode, p.stdout


def test_a_file_root_doesnt_own_alone_or_a_link_out_is_refused(tmp_path):
    release = tmp_path / "release"
    release.mkdir()
    (release / "manifest.json").write_text(json.dumps({"files": []}))
    assert check(release) == (0, "")
    (release / "theirs").write_text("")
    os.chown(release / "theirs", 1000, 1000)
    (release / "shared").write_text("")
    (release / "shared").chmod(0o666)
    (release / "out").symlink_to("/etc/passwd")
    status, out = check(release)
    assert status == 1
    assert "theirs: belongs to uid 1000, not root\n" in out
    assert "shared: others may write it\n" in out
    assert "out: a link out of the release\n" in out


def test_a_file_the_manifest_doesnt_list_is_refused(tmp_path):
    release = tmp_path / "release"
    (release / "scripts").mkdir(parents=True)
    (release / "scripts" / "listed").write_text("x")
    entry = {
        "path": "scripts/listed",
        "size": 1,
        "sha256": hashlib.sha256(b"x").hexdigest(),
    }
    (release / "manifest.json").write_text(json.dumps({"files": [entry]}))
    assert check(release) == (0, "")
    (release / "scripts" / "extra").write_text("y")
    assert check(release) == (1, "scripts/extra: not in manifest.json\n")


def test_a_bytecode_file_the_manifest_doesnt_list_is_refused(tmp_path):
    release = tmp_path / "release"
    (release / "scripts" / "__pycache__").mkdir(parents=True)
    (release / "manifest.json").write_text(json.dumps({"files": []}))
    assert check(release) == (0, "")
    (release / "scripts" / "__pycache__" / "x.cpython-313.pyc").write_text("z")
    status, out = check(release)
    assert status == 1
    assert "scripts/__pycache__/x.cpython-313.pyc: not in manifest.json\n" in out


def test_a_link_to_a_folder_the_manifest_doesnt_list_is_refused(tmp_path):
    release = tmp_path / "release"
    (release / "real").mkdir(parents=True)
    (release / "manifest.json").write_text(json.dumps({"files": []}))
    (release / "inside").symlink_to("real")
    status, out = check(release)
    assert status == 1
    assert "inside: not in manifest.json\n" in out
