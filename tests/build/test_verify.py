"""release/verify.py accepts a release whose attestations and digests check out, and refuses one
that doesn't."""

import hashlib
import os
import shutil
import subprocess

import pytest

from buildfix import COMMIT, REPO, environment, fake_tools, make_release

VERIFY = os.path.join(REPO, "release", "verify.py")
# gh refuses the files named in $REFUSED and records every call.
GH = 'echo "$*" >>"$CALLS"\ncase " $REFUSED " in *" $(basename "$3") "*) exit 1 ;; esac'
POLICY = (
    "--repo znerol2/nmos-rpi-airplay"
    " --signer-workflow znerol2/nmos-rpi-airplay/.github/workflows/release.yml"
    f" --source-ref refs/tags/v1.2.3 --source-digest {COMMIT} --deny-self-hosted-runners"
)


def download(tmp_path, change=None):
    """A downloaded release: the tarball, manifest.json, an SBOM and SHA256SUMS. change(release)
    runs after the manifest is written and before the tarball is packed."""
    env = environment(tmp_path)
    release = make_release(str(tmp_path / "release"))
    subprocess.run(["python3", "-I", f"{REPO}/release/manifest.py", release], env=env, check=True)
    if change:
        change(release)
    folder = tmp_path / "download"
    folder.mkdir()
    command = ["sh", f"{REPO}/release/pack.sh", release, str(folder)]
    subprocess.run(command, env=env, check=True, capture_output=True)
    shutil.copy(os.path.join(release, "manifest.json"), folder)
    (folder / "sbom.spdx.json").write_text("{}\n")
    names = sorted(os.listdir(folder))
    sums = [f"{hashlib.sha256((folder / n).read_bytes()).hexdigest()}  {n}\n" for n in names]
    (folder / "SHA256SUMS").write_text("".join(sums))
    return folder


def verify(tmp_path, *args, refused=""):
    path = fake_tools(tmp_path / "bin", gh=GH)
    env = dict(os.environ, PATH=path, CALLS=str(tmp_path / "calls"), REFUSED=refused)
    command = ["python3", "-I", VERIFY, *args]
    result = subprocess.run(command, env=env, capture_output=True, text=True)
    return result.returncode, result.stdout


def check(tmp_path, folder, refused=""):
    return verify(tmp_path, str(folder), "v1.2.3", COMMIT, refused=refused)


def test_a_release_that_checks_out_passes_the_whole_policy(tmp_path):
    folder = download(tmp_path)
    assert check(tmp_path, folder) == (0, "")
    calls = (tmp_path / "calls").read_text().splitlines()
    names = sorted(os.listdir(folder))
    assert calls == [f"attestation verify {folder}/{name} {POLICY}" for name in names]


def test_a_changed_file_fails(tmp_path):
    folder = download(tmp_path)
    (folder / "sbom.spdx.json").write_text('{"changed": true}\n')
    code, output = check(tmp_path, folder)
    assert code == 1
    assert "sbom.spdx.json: sha256 differs from SHA256SUMS" in output


def test_a_file_missing_from_the_sums_fails(tmp_path):
    folder = download(tmp_path)
    (folder / "extra.txt").write_text("not listed\n")
    code, output = check(tmp_path, folder)
    assert code == 1
    assert "extra.txt: missing from SHA256SUMS" in output


def test_a_listed_file_missing_from_the_folder_fails(tmp_path):
    folder = download(tmp_path)
    (folder / "sbom.spdx.json").unlink()
    code, output = check(tmp_path, folder)
    assert code == 1
    assert "sbom.spdx.json: in SHA256SUMS, but not in" in output


def change_receiver(release):
    with open(os.path.join(release, "bin", "rtp_rx"), "wb") as f:
        f.write(b"another receiver")


def add_member(release):
    with open(os.path.join(release, "bin", "extra"), "wb") as f:
        f.write(b"not in the manifest")


@pytest.mark.parametrize(
    "change, expected",
    [
        (change_receiver, "bin/rtp_rx differs from manifest.json"),
        (add_member, "bin/extra is not in manifest.json"),
    ],
    ids=["changed", "extra"],
)
def test_a_tarball_that_differs_from_its_manifest_fails(tmp_path, change, expected):
    code, output = check(tmp_path, download(tmp_path, change))
    assert code == 1
    assert expected in output


def test_a_file_that_gh_refuses_fails_before_any_other_check(tmp_path):
    folder = download(tmp_path)
    tarball = next(name for name in os.listdir(folder) if name.endswith(".tar.gz"))
    (folder / "sbom.spdx.json").write_text('{"changed": true}\n')
    code, output = check(tmp_path, folder, refused=tarball)
    assert code == 1
    assert output.splitlines() == [
        f"{tarball}: no valid attestation from"
        f" znerol2/nmos-rpi-airplay/.github/workflows/release.yml for v1.2.3 at {COMMIT}"
    ]


def test_a_wrong_command_line_shows_the_usage(tmp_path):
    code, _ = verify(tmp_path, str(tmp_path), "v1.2.3")
    assert code == 2
