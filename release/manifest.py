"""Writes manifest.json into a release folder, the record of what the release holds and was built
from.

    python3 -I release/manifest.py RELEASE_FOLDER

release/build.sh sets the environment: VERSION, SOURCE_COMMIT, TAG, PATCHES (paths in the
repository), BUNDLED_PACKAGES and the pins of scripts/build-common.sh. The build image is the
reference in release/build-image, if the commit has one. Every file of the release is listed with
its size and sha256; a link is listed by the file it points to.
"""

import hashlib
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def digest(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def refuse_folder_links(release, folder, folders):
    for name in folders:
        path = os.path.join(folder, name)
        if os.path.islink(path):
            sys.exit(f"{os.path.relpath(path, release)}: the release carries no link to a folder")


def release_files(release):
    for folder, folders, names in os.walk(release):
        refuse_folder_links(release, folder, folders)
        for name in names:
            path = os.path.join(folder, name)
            relative = os.path.relpath(path, release)
            if name.endswith(".pyc"):
                sys.exit(f"{relative}: the release carries no Python bytecode")
            if relative != "manifest.json":
                yield {"path": relative, "sha256": digest(path), "size": os.path.getsize(path)}


def downloads(name):
    """The lines of a download list in release/, as url and sha256."""
    with open(os.path.join(REPO, "release", name)) as f:
        return [dict(zip(("sha256", "url"), line.split())) for line in f]


def build_image():
    path = os.path.join(REPO, "release", "build-image")
    if not os.path.exists(path):
        return None
    with open(path) as f:
        return f.read().strip()


def bundled_packages(path):
    """The build image packages whose libraries the release carries, from "NAME VERSION" lines."""
    with open(path) as f:
        return [dict(zip(("name", "version"), line.split())) for line in f]


def manifest(release, env):
    return {
        "version": env["VERSION"],
        "source_commit": env["SOURCE_COMMIT"],
        "tag": env["TAG"] or None,
        "build_image": build_image(),
        "upstream": {
            "nmos-cpp": env["NMOS_CPP_COMMIT"],
            "nqptp": env["NQPTP_COMMIT"],
            "shairport-sync": env["SHAIRPORT_SYNC_COMMIT"],
            "linux": env["KERNEL_COMMIT"],
        },
        "kernel_release": env["KERNEL_RELEASE"],
        "patches": {
            os.path.basename(p): digest(os.path.join(REPO, p)) for p in env["PATCHES"].split()
        },
        "stage_packages": downloads("stage-debs.txt"),
        "build_inputs": downloads("build-inputs.txt"),
        "bundled_packages": bundled_packages(env["BUNDLED_PACKAGES"]),
        "files": sorted(release_files(release), key=lambda entry: entry["path"]),
    }


def main(release):
    with open(os.path.join(release, "manifest.json"), "w") as f:
        json.dump(manifest(release, os.environ), f, indent=2)
        f.write("\n")


if __name__ == "__main__":
    main(sys.argv[1])
