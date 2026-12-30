"""Checks a downloaded gateway release before you install it.

    python3 -I release/verify.py FOLDER TAG COMMIT

FOLDER holds the files of one release: the tarball, manifest.json, the SBOM and SHA256SUMS. TAG
and COMMIT name the release you expect, for example v0.1.0 and its full commit hash. Each file
must have a provenance attestation from this repository's release workflow for that tag and
commit, checked with `gh attestation verify`, and must match SHA256SUMS. Every file in the
tarball must match manifest.json, which must list every file in it. Prints each problem and exits
1 when there is one, after the attestations if any of them fail.
"""

import hashlib
import json
import os
import subprocess
import sys
import tarfile

REPOSITORY = "znerol2/nmos-rpi-airplay"
WORKFLOW = f"{REPOSITORY}/.github/workflows/release.yml"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(folder, name):
    with open(os.path.join(folder, name), "rb") as f:
        return f.read()


def attestation_problems(folder, names, tag, commit):
    for name in names:
        command = ["gh", "attestation", "verify", os.path.join(folder, name)]
        command += ["--repo", REPOSITORY, "--signer-workflow", WORKFLOW]
        command += ["--source-ref", f"refs/tags/{tag}", "--source-digest", commit]
        command += ["--deny-self-hosted-runners"]
        if subprocess.run(command, stdout=subprocess.DEVNULL).returncode != 0:
            yield f"{name}: no valid attestation from {WORKFLOW} for {tag} at {commit}"


def sum_problems(folder, names):
    sums = {}
    for line in read(folder, "SHA256SUMS").decode().splitlines():
        value, name = line.split(maxsplit=1)
        sums[name.lstrip("*")] = value
    for name in names:
        if name == "SHA256SUMS":
            continue
        if name not in sums:
            yield f"{name}: missing from SHA256SUMS"
        elif digest(read(folder, name)) != sums[name]:
            yield f"{name}: sha256 differs from SHA256SUMS"
    for name in sorted(set(sums) - set(names)):
        yield f"{name}: in SHA256SUMS, but not in {folder}"


def tarball_problems(folder, tarball, tag, commit):
    manifest_data = read(folder, "manifest.json")
    manifest = json.loads(manifest_data)
    if (manifest["tag"], manifest["source_commit"]) != (tag, commit):
        yield f"manifest.json: names {manifest['tag']} at {manifest['source_commit']}"
    with tarfile.open(os.path.join(folder, tarball)) as tar:
        if tar.extractfile("./manifest.json").read() != manifest_data:
            yield f"{tarball}: its manifest.json differs from manifest.json"
        members = {m.name.removeprefix("./") for m in tar.getmembers() if not m.isdir()}
        for name in sorted(members - {entry["path"] for entry in manifest["files"]}):
            if name != "manifest.json":
                yield f"{tarball}: {name} is not in manifest.json"
        for entry in manifest["files"]:
            try:
                data = tar.extractfile("./" + entry["path"]).read()
            except KeyError:
                yield f"{tarball}: {entry['path']} is missing"
                continue
            if (digest(data), len(data)) != (entry["sha256"], entry["size"]):
                yield f"{tarball}: {entry['path']} differs from manifest.json"


def main(folder, tag, commit):
    names = sorted(os.listdir(folder))
    tarballs = [name for name in names if name.endswith(".tar.gz")]
    if len(tarballs) != 1:
        print(f"{folder}: expected one tarball, found {len(tarballs)}")
        return 1
    # The other checks read the files, so they run only on files that passed this one.
    problems = list(attestation_problems(folder, names, tag, commit))
    if not problems:
        problems = list(sum_problems(folder, names))
        problems += list(tarball_problems(folder, tarballs[0], tag, commit))
    for problem in problems:
        print(problem)
    return 1 if problems else 0


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print("usage: verify.py FOLDER TAG COMMIT", file=sys.stderr)
        sys.exit(2)
    sys.exit(main(*sys.argv[1:]))
