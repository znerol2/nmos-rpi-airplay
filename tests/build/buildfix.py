"""Fixtures for the build script tests: fake tools, small git repositories, a source tree made
from a patch and small packed releases."""

import os
import re
import subprocess

from helpers import REPO

SCRIPTS = os.path.join(REPO, "scripts")
GIT_IDENTITY = {
    "GIT_AUTHOR_NAME": "test",
    "GIT_AUTHOR_EMAIL": "test@example.com",
    "GIT_COMMITTER_NAME": "test",
    "GIT_COMMITTER_EMAIL": "test@example.com",
}


def git(folder, *args):
    result = subprocess.run(
        ["git", "-C", str(folder), *args],
        check=True,
        capture_output=True,
        text=True,
        env=dict(os.environ, **GIT_IDENTITY),
    )
    return result.stdout.strip()


def commit_files(folder, files, message="test"):
    """Writes the files, commits them and returns the commit hash. Creates the repository first
    if the folder has none."""
    os.makedirs(folder, exist_ok=True)
    if not os.path.isdir(os.path.join(folder, ".git")):
        git(folder, "init", "-q")
    for name, text in files.items():
        with open(os.path.join(folder, name), "w") as f:
            f.write(text)
    git(folder, "add", "-A")
    git(folder, "commit", "-q", "-m", message)
    return git(folder, "rev-parse", "HEAD")


def fake_tools(folder, **scripts):
    """Writes one executable shell script per name into folder and returns a PATH that finds
    them first."""
    os.makedirs(folder, exist_ok=True)
    for name, body in scripts.items():
        path = os.path.join(folder, name)
        with open(path, "w") as f:
            f.write("#!/bin/sh\n" + body + "\n")
        os.chmod(path, 0o755)
    return f"{folder}:{os.environ['PATH']}"


def old_side_tree(folder, patch_path, filler="filler\n"):
    """Writes the files a unified diff changes, holding the lines each hunk expects to find.
    The hunks are far enough apart that each one still applies on its own."""
    text = open(patch_path).read()
    name = None
    for line in text.splitlines(keepends=True):
        match = re.match(r"\+\+\+ (?:b/)?(\S+)", line)
        if match:
            name = os.path.join(folder, match.group(1))
            os.makedirs(os.path.dirname(name), exist_ok=True)
            open(name, "w").close()
        elif name and line.startswith("@@"):
            open(name, "a").write(filler * 5)
        elif name and line[:1] in (" ", "-") and not line.startswith("---"):
            open(name, "a").write(line[1:])


# A small release for the manifest, pack and verify tests: a program, a script, a library with a
# link to it and an empty file.
COMMIT = "0123456789abcdef" * 2 + "01234567"
FILES = {
    "bin/rtp_rx": (b"\x7fELF receiver", 0o755),
    "scripts/aes67-ptp-run.sh": (b"#!/bin/sh\n", 0o644),
    "root/usr/lib/libpipewire-0.3.so.0.1402.0": (b"library", 0o644),
    "wpconf/empty.conf": (b"", 0o644),
}
LINK = ("root/usr/lib/libpipewire-0.3.so.0", "libpipewire-0.3.so.0.1402.0")


def make_release(folder, loose=False):
    """Writes the files. A loose copy writes them in another order, with later times, with write
    access for everyone and with another owner, as another build machine might."""
    for name, (data, mode) in sorted(FILES.items(), reverse=loose):
        path = os.path.join(folder, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(data)
        os.chmod(path, mode | (0o022 if loose else 0))
        if loose:
            os.utime(path, (1e9, 1e9))
            os.chown(path, 1000, 1000)
    os.symlink(LINK[1], os.path.join(folder, LINK[0]))
    return folder


def environment(tmp_path):
    """The environment release/build.sh gives the manifest and the pack step."""
    bundled = tmp_path / "bundled.txt"
    bundled.write_text("libcpprest2.10 2.10.19-2\n")
    names = ("NMOS_CPP_COMMIT", "NQPTP_COMMIT", "SHAIRPORT_SYNC_COMMIT", "KERNEL_COMMIT")
    pins = {name: "ab" * 20 for name in names}
    return dict(
        os.environ,
        **pins,
        VERSION="1.2.3",
        SOURCE_COMMIT=COMMIT,
        SOURCE_DATE_EPOCH="1700000000",
        TAG="v1.2.3",
        KERNEL_RELEASE="6.18.65+rpt-rpi-v8",
        PATCHES="scripts/patches/snd-bcm2835-follow-played-total.patch",
        BUNDLED_PACKAGES=str(bundled),
    )


def pack(release, out, env):
    """Writes the manifest and the tarball and returns the tarball's path."""
    subprocess.run(["python3", "-I", f"{REPO}/release/manifest.py", release], env=env, check=True)
    os.makedirs(out)
    command = ["sh", f"{REPO}/release/pack.sh", release, out]
    return subprocess.run(
        command, env=env, check=True, capture_output=True, text=True
    ).stdout.strip()
