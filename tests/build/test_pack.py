"""Tests of the release's pack step, from the manifest to the board's check of the tarball."""

import hashlib
import json
import os
import shutil
import subprocess
import tempfile

import jsonschema
import pytest

from buildfix import FILES, LINK, REPO, environment, make_release, pack

CHECK = os.path.join(REPO, "ansible", "files", "check-release.py")
ROOT_ONLY = pytest.mark.skipif(os.geteuid() != 0, reason="changes owners, as a build as root does")


@pytest.fixture
def shm():
    """A folder on tmpfs, which lists a folder's files in the order they were made. On the
    container's overlay file system, the order would come from the names alone."""
    folder = tempfile.mkdtemp(dir="/dev/shm")
    yield folder
    shutil.rmtree(folder)


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


@ROOT_ONLY
def test_two_packs_from_clean_folders_have_the_same_digest(tmp_path, shm):
    env = environment(tmp_path)
    first = pack(make_release(f"{shm}/a"), f"{shm}/out-a", env)
    second = pack(make_release(f"{shm}/b", loose=True), f"{shm}/out-b", env)
    assert os.path.basename(first) == "nmos-rpi-airplay-gateway-1.2.3-0123456789ab-arm64.tar.gz"
    assert sha256(first) == sha256(second)
    with open(first, "rb") as f:
        header = f.read(8)
    # The flags hold no file name, and the time field is 0.
    assert header[3] & 0x08 == 0
    assert header[4:8] == bytes(4)


def test_manifest_lists_every_file_and_the_sources(tmp_path):
    release = make_release(str(tmp_path / "release"))
    pack(release, str(tmp_path / "out"), environment(tmp_path))
    with open(os.path.join(release, "manifest.json")) as f:
        manifest = json.load(f)
    with open(os.path.join(REPO, "release", "manifest.schema.json")) as f:
        jsonschema.validate(manifest, json.load(f))
    listed = {entry["path"]: entry for entry in manifest["files"]}
    assert set(listed) == set(FILES) | {LINK[0]}
    assert listed[LINK[0]]["sha256"] == hashlib.sha256(b"library").hexdigest()
    assert listed["wpconf/empty.conf"]["size"] == 0
    assert manifest["upstream"] == {
        "nmos-cpp": "ab" * 20,
        "nqptp": "ab" * 20,
        "shairport-sync": "ab" * 20,
        "linux": "ab" * 20,
    }
    assert manifest["bundled_packages"] == [{"name": "libcpprest2.10", "version": "2.10.19-2"}]
    assert manifest["build_image"] == build_image()
    assert "build" not in manifest


def build_image():
    path = os.path.join(REPO, "release", "build-image")
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return f.read().strip()


def test_sbom_lists_the_contents_with_the_commit_time(tmp_path):
    release = make_release(str(tmp_path / "release"))
    env = environment(tmp_path)
    pack(release, str(tmp_path / "out"), env)
    command = ["python3", "-I", f"{REPO}/release/sbom.py", os.path.join(release, "manifest.json")]
    sbom = json.loads(subprocess.run(command, env=env, check=True, capture_output=True).stdout)
    assert sbom["creationInfo"]["created"] == "2023-11-14T22:13:20Z"
    ids = {package["name"]: package["SPDXID"] for package in sbom["packages"]}
    relations = {
        (r["spdxElementId"], r["relationshipType"], r["relatedSpdxElement"])
        for r in sbom["relationships"]
    }
    gateway = ids["nmos-rpi-airplay-gateway"]
    assert (gateway, "CONTAINS", ids["linuxptp"]) in relations
    assert (gateway, "CONTAINS", ids["libcpprest2.10"]) in relations
    assert (gateway, "CONTAINS", ids["nqptp"]) in relations
    assert (gateway, "CONTAINS", ids["shairport-sync"]) in relations
    assert (ids["linux-kbuild-6.18.65+rpt"], "BUILD_DEPENDENCY_OF", gateway) in relations


@pytest.mark.skipif(os.geteuid() != 0, reason="unpacks as root, as the playbook does")
def test_check_release_accepts_the_unpacked_tarball_and_refuses_a_changed_or_missing_file(
    tmp_path,
):
    tarball = pack(
        make_release(str(tmp_path / "release")), str(tmp_path / "out"), environment(tmp_path)
    )
    results = []
    for change in (None, "changed", "missing"):
        folder = tmp_path / f"unpacked-{change}"
        folder.mkdir()
        unpack = ["tar", "-xzf", tarball, "-C", str(folder), "--no-same-owner"]
        subprocess.run(unpack + ["--no-same-permissions"], check=True)
        if change == "changed":
            (folder / "bin" / "rtp_rx").write_bytes(b"another receiver")
        elif change == "missing":
            (folder / "scripts" / "aes67-ptp-run.sh").unlink()
        results.append(subprocess.run(["python3", "-I", CHECK, str(folder)]).returncode)
    assert results == [0, 1, 1]


def test_the_manifest_refuses_a_release_with_bytecode(tmp_path):
    release = make_release(str(tmp_path / "release"))
    os.makedirs(f"{release}/scripts/__pycache__")
    with open(f"{release}/scripts/__pycache__/x.cpython-313.pyc", "wb") as f:
        f.write(b"z")
    command = ["python3", "-I", f"{REPO}/release/manifest.py", release]
    result = subprocess.run(command, env=environment(tmp_path), capture_output=True, text=True)
    assert result.returncode != 0
    assert "x.cpython-313.pyc: the release carries no Python bytecode" in result.stderr


def test_the_build_refuses_a_release_with_a_link_to_a_folder(tmp_path):
    release = make_release(str(tmp_path / "release"))
    os.symlink("../scripts", f"{release}/bin/scripts")
    with pytest.raises(subprocess.CalledProcessError) as failed:
        pack(release, str(tmp_path / "out"), environment(tmp_path))
    assert failed.value.cmd[-1] == release
    assert not os.path.exists(tmp_path / "out")
    command = ["python3", "-I", f"{REPO}/release/manifest.py", release]
    result = subprocess.run(command, env=environment(tmp_path), capture_output=True, text=True)
    assert "bin/scripts: the release carries no link to a folder" in result.stderr
