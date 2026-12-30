"""Checks an unpacked gateway release before the board uses it:

    python3 -I check-release.py RELEASE_FOLDER

Every file that manifest.json lists, by its path in the release, must match its size and sha256,
and the release holds no other file, a link to a folder or a bytecode file included. The gateway's
programs run with -B, so they write no bytecode into the release.
Root runs the release, so every path in it must belong to root, only root may write it, and a link
must stay inside the release. Prints each problem and exits 1 when there is one.
"""

import hashlib
import json
import os
import stat
import sys


def digest(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def unlisted_problems(release, files):
    listed = {entry["path"] for entry in files} | {"manifest.json"}
    for folder, folders, names in os.walk(release):
        links = [name for name in folders if os.path.islink(os.path.join(folder, name))]
        folders[:] = [name for name in folders if name not in links]
        for name in names + links:
            path = os.path.relpath(os.path.join(folder, name), release)
            if path not in listed:
                yield f"{path}: not in manifest.json"


def manifest_problems(release):
    with open(os.path.join(release, "manifest.json")) as f:
        files = json.load(f)["files"]
    yield from unlisted_problems(release, files)
    for entry in files:
        path = os.path.join(release, entry["path"])
        if not os.path.isfile(path):
            yield f"{entry['path']}: missing"
        elif os.path.getsize(path) != entry["size"] or digest(path) != entry["sha256"]:
            yield f"{entry['path']}: sha256 or size differs from manifest.json"


def path_problems(release, path):
    info = os.lstat(path)
    name = os.path.relpath(path, release)
    if info.st_uid != 0:
        yield f"{name}: belongs to uid {info.st_uid}, not root"
    if stat.S_ISLNK(info.st_mode):
        if os.path.commonpath([release, os.path.realpath(path)]) != release:
            yield f"{name}: a link out of the release"
    elif info.st_mode & (stat.S_IWGRP | stat.S_IWOTH):
        yield f"{name}: others may write it"


def owner_problems(release):
    yield from path_problems(release, release)
    for folder, folders, files in os.walk(release):
        for name in folders + files:
            yield from path_problems(release, os.path.join(folder, name))


def main(release):
    release = os.path.realpath(release)
    problems = list(owner_problems(release)) + list(manifest_problems(release))
    for problem in problems:
        print(problem)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
