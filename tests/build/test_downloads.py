"""Every download of the release build is pinned by version and sha256, and a download that
doesn't match its sha256 stops the build."""

import hashlib
import os
import re
import subprocess

import pytest

from buildfix import REPO, SCRIPTS, fake_tools

COMMON = os.path.join(SCRIPTS, "build-common.sh")
DRIVER_SCRIPT = os.path.join(SCRIPTS, "build-snd-bcm2835.sh")
PATCH = os.path.join(SCRIPTS, "patches", "snd-bcm2835-follow-played-total.patch")
# NAME_VERSION_ARCH.deb, NAME_VERSION.dsc and the source tarballs of a .dsc.
VERSIONED = re.compile(r"[a-z0-9.+-]+_[0-9][\w.+~:-]*(_(arm64|all)\.deb|\.dsc|\.tar\.\w+)")


@pytest.mark.parametrize("name", ["stage-debs.txt", "build-inputs.txt"])
def test_each_download_has_a_version_and_a_sha256(name):
    with open(os.path.join(REPO, "release", name)) as f:
        lines = f.read().splitlines()
    assert lines
    for line in lines:
        sha256, url = line.split()
        assert re.fullmatch(r"[0-9a-f]{64}", sha256), line
        assert VERSIONED.fullmatch(os.path.basename(url)), line


def fetch(tmp_path, listed_sum):
    source = tmp_path / "pipewire_1.4.2.orig.tar.bz2"
    source.write_bytes(b"source")
    listed = tmp_path / "list.txt"
    listed.write_text(f"{listed_sum} file://{source}\n")
    # curl -fsSL -o FILE URL, for a file:// URL.
    path = fake_tools(tmp_path / "bin", curl='cp "${4#file://}" "$3"')
    command = f". {COMMON} && fetch_listed {listed} {tmp_path}/downloads"
    env = dict(os.environ, PATH=path)
    return subprocess.run(["sh", "-c", command], env=env, capture_output=True, text=True)


def test_a_download_that_matches_its_sha256_is_kept(tmp_path):
    result = fetch(tmp_path, hashlib.sha256(b"source").hexdigest())
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "downloads" / "pipewire_1.4.2.orig.tar.bz2").read_bytes() == b"source"


def test_a_download_that_differs_from_its_sha256_stops_the_build(tmp_path):
    result = fetch(tmp_path, "0" * 64)
    assert result.returncode != 0
    assert "doesn't match its sha256" in result.stderr


def test_driver_sources_that_differ_from_their_sha256_stop_the_build(tmp_path):
    # curl writes the same text for every file; dpkg-deb and make record that they ran.
    calls = tmp_path / "calls"
    path = fake_tools(
        tmp_path / "bin",
        curl='while [ "$1" != -o ]; do shift; done; echo changed >"$2"',
        **{"dpkg-deb": f"echo dpkg-deb >>{calls}", "make": f"echo make >>{calls}"},
    )
    env = dict(os.environ, PATH=path, WORK=str(tmp_path / "work"))
    command = ["sh", DRIVER_SCRIPT, PATCH, str(tmp_path), str(tmp_path / "out")]
    result = subprocess.run(command, env=env, capture_output=True, text=True)
    assert result.returncode != 0
    assert "don't match release/snd-bcm2835-sources.sha256" in result.stderr
    assert not calls.exists(), "the build went on with sources it didn't check"
