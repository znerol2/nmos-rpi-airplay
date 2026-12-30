"""A reused workspace never builds silently: a stale or changed source folder stops the build."""

import os
import subprocess

from buildfix import REPO, SCRIPTS, commit_files, fake_tools, git

NMOS_BUILD_SCRIPT = os.path.join(REPO, "nmos", "build", "build-nmoscpp-container.sh")
COMMON = os.path.join(SCRIPTS, "build-common.sh")


def sh(command):
    return subprocess.run(["sh", "-c", f". {COMMON} && {command}"], capture_output=True, text=True)


def test_reused_nmos_cpp_clone_at_another_commit_stops_the_build(tmp_path):
    work = tmp_path / "work"
    commit_files(work / "aes67-nmos" / "src", {"README": "not the pinned revision\n"})
    path = fake_tools(
        tmp_path / "bin", **{"apt-get": "exit 0", "cmake": "exit 0", "ninja": "exit 0"}
    )
    result = subprocess.run(
        ["sh", NMOS_BUILD_SCRIPT],
        env=dict(os.environ, PATH=path, WORK=str(work)),
        capture_output=True,
        text=True,
    )
    status = (work / "aes67-nmos" / "status.txt").read_text()
    assert "DONE OK" not in status, "the build used a clone that is not at the pinned revision"
    assert result.returncode != 0


def test_checkout_with_local_changes_stops_the_build(tmp_path):
    pinned = commit_files(tmp_path / "src", {"file.c": "int x;\n"})
    assert sh(f"verify_pinned {tmp_path}/src {pinned}").returncode == 0
    (tmp_path / "src" / "file.c").write_text("int y;\n")
    result = sh(f"verify_pinned {tmp_path}/src {pinned}")
    assert result.returncode != 0
    assert "local changes" in result.stderr


def test_clone_pinned_replaces_a_stale_folder(tmp_path):
    origin = tmp_path / "origin"
    pinned = commit_files(origin, {"file.c": "int x;\n"})
    commit_files(origin, {"file.c": "int y;\n"})
    stale = tmp_path / "stale"
    stale.mkdir()
    (stale / "left-over").write_text("from an earlier build\n")
    result = sh(f"clone_pinned {origin} {pinned} {stale}")
    assert result.returncode == 0, result.stderr
    assert git(stale, "rev-parse", "HEAD") == pinned
    assert not (stale / "left-over").exists()


def test_clone_pinned_stops_when_the_commit_is_missing(tmp_path):
    origin = tmp_path / "origin"
    commit_files(origin, {"file.c": "int x;\n"})
    result = sh(f"clone_pinned {origin} {'0' * 40} {tmp_path}/copy")
    assert result.returncode != 0
    assert "has no commit" in result.stderr


def test_a_failed_copy_of_the_json_and_jwt_headers_stops_the_build(tmp_path):
    pinned = subprocess.run(
        ["sh", "-c", f". {COMMON} && echo $NMOS_CPP_COMMIT"], capture_output=True, text=True
    ).stdout.strip()
    work = tmp_path / "work"
    (work / "aes67-nmos" / "src" / "Development").mkdir(parents=True)
    path = fake_tools(
        tmp_path / "bin",
        git=f'case "$*" in *rev-parse*) echo {pinned} ;; esac',
        cmake="exit 0",
        ninja="exit 0",
    )
    result = subprocess.run(
        ["sh", NMOS_BUILD_SCRIPT],
        env=dict(os.environ, PATH=path, WORK=str(work)),
        capture_output=True,
        text=True,
    )
    status = (work / "aes67-nmos" / "status.txt").read_text()
    assert result.returncode == 1
    assert "DONE FAIL copy third_party" in status
    assert "DONE OK" not in status
    assert "could not copy" in result.stderr
