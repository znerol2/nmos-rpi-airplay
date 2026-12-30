"""The release carries the AirPlay programs, the packages they need and the commits they come
from."""

import glob
import json
import tarfile

from airplay_support import run_release_build


def test_the_release_holds_the_programs_their_direct_packages_and_their_commits(tmp_path):
    result, commits = run_release_build(tmp_path)
    assert result.returncode == 0, result.stderr
    with open(tmp_path / "out" / "manifest.json") as f:
        manifest = json.load(f)
    listed = {entry["path"] for entry in manifest["files"]}
    assert {"bin/nqptp", "bin/shairport-sync", "airplay-packages.txt"} <= listed
    assert manifest["upstream"]["nqptp"] == commits["nqptp"]
    assert manifest["upstream"]["shairport-sync"] == commits["shairport-sync"]
    (tarball,) = glob.glob(str(tmp_path / "out" / "*.tar.gz"))
    with tarfile.open(tarball) as tar:
        packages = tar.extractfile("./airplay-packages.txt").read().decode().split()
    assert packages == ["pkg-libc", "pkg-libssl"]


def test_a_library_that_no_package_owns_stops_the_release_build(tmp_path):
    result, _ = run_release_build(tmp_path, unowned="/libssl.so.3")
    assert result.returncode != 0
    assert "no package owns" in result.stderr
    assert not glob.glob(str(tmp_path / "out" / "*.tar.gz"))
