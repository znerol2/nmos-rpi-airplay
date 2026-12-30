"""Fake gateway releases and runs of the playbooks against this container.

A fake release has the layout of a real one: the repository's scripts and adapter, and shims for
the programs, the staged PipeWire and the patched analog driver. Its files belong to a user other
than root and some are writable by everyone, as they might in a tarball built on another machine.
Its manifest lists every file.
"""

import glob
import gzip
import hashlib
import io
import json
import glob
import os
import re
import subprocess
import tarfile

from helpers import REPO

KERNEL = os.uname().release
SHIMS = (
    "bin/rtp_rx",
    "bin/aes67-sender",
    "bin/aes67-nmos",
    "bin/nqptp",
    "bin/shairport-sync",
    "root/usr/bin/pipewire",
    "root/usr/bin/wireplumber",
    "root/usr/sbin/ptp4l",
    "root/usr/sbin/pmc",
)
# The node's libraries that the release bundles from the build image.
NODE_LIBRARIES = (
    "libboost_chrono.so.1.83.0",
    "libboost_thread.so.1.83.0",
    "libcpprest.so.2.10",
    "libdns_sd.so.1",
)
# The packages of the libraries that nqptp and shairport-sync need. The board has this one.
AIRPLAY_PACKAGES = ("libsndfile1",)
DRIVER = f"modules/{KERNEL}/snd-bcm2835.ko"
PROFILE = "wpconf/wireplumber.conf.d/gateway.conf"


def read_folder(name, source):
    files = {}
    for entry in sorted(os.listdir(source)):
        path = os.path.join(source, entry)
        if os.path.isfile(path):
            with open(path, "rb") as f:
                files[f"{name}/{entry}"] = f.read()
    return files


def release_files(label, packages=AIRPLAY_PACKAGES, replace=None):
    """Every file of the release by its path. The label marks the programs and the units;
    replace gives the bytes of files that the release has in another form."""
    files = {name: f"#!/bin/sh\n# {label}\n".encode() for name in SHIMS}
    files.update(read_folder("scripts", os.path.join(REPO, "scripts")))
    files.update(read_folder("setup", os.path.join(REPO, "setup")))
    for name in sorted(glob.glob(os.path.join(REPO, "nmos", "*.py"))):
        if not os.path.basename(name).startswith("mock_"):
            with open(name, "rb") as f:
                files["nmos/" + os.path.basename(name)] = f.read()
    for name in [n for n in files if n.endswith(".service")]:
        files[name] += f"# {label}\n".encode()
    with open(os.path.join(REPO, "release", PROFILE), "rb") as f:
        files[PROFILE] = f.read()
    files["wpconf/wireplumber.conf"] = b"context.properties = {}\n"
    for name in NODE_LIBRARIES:
        files[f"lib/{name}"] = b""
    files["airplay-packages.txt"] = "".join(f"{name}\n" for name in packages).encode()
    files[DRIVER] = label.encode()
    files.update(replace or {})
    return files


def manifest(files):
    entries = [
        {"path": name, "sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}
        for name, data in files.items()
    ]
    return {"source_commit": "0" * 40, "tag": None, "build": "local build", "files": entries}


def add(tar, name, data, mode):
    info = tarfile.TarInfo(name)
    info.size = len(data)
    info.mode = mode
    info.uid = info.gid = 1000
    tar.addfile(info, io.BytesIO(data))


def make_release(
    path, label, corrupt=False, missing=False, packages=AIRPLAY_PACKAGES, replace=None
):
    """Writes a release tarball to path. corrupt changes a program after the manifest records it;
    missing leaves one listed file out; packages are what the release asks the board to install
    for nqptp and shairport-sync; replace gives the bytes of files to swap, by path."""
    files = release_files(label, packages, replace)
    listed = manifest(files)
    if corrupt:
        files["bin/rtp_rx"] += b"# changed\n"
    if missing:
        del files["scripts/aes67-ptp-run.sh"]
    # The same label gives the same bytes, so a second install sees the release it already has.
    with gzip.GzipFile(path, "wb", mtime=0) as packed, tarfile.open(
        fileobj=packed, mode="w"
    ) as tar:
        add(tar, "manifest.json", json.dumps(listed).encode(), 0o666)
        for name, data in files.items():
            add(tar, name, data, 0o777)
    return path


def run_playbook(inventory, *playbooks):
    """Runs the playbooks one after the other, each on its own, and stops at the first that fails.
    Returns the exit status, the output and the number of changed tasks."""
    env = dict(os.environ, ANSIBLE_HOME="/tmp/ansible-home", ANSIBLE_NOCOLOR="1")
    status, output, changed = 0, "", 0
    for playbook in playbooks or ("image.yml", "device.yml"):
        command = ["ansible-playbook", "-i", inventory, os.path.join(REPO, "ansible", playbook)]
        # The container can't download the access point's packages. An extra variable is the only
        # way to override the role's own.
        command += ["-e", '{"access_point_packages": ["nftables"]}']
        p = subprocess.run(command, capture_output=True, text=True, env=env)
        output += p.stdout + p.stderr
        found = re.search(r"changed=(\d+)", p.stdout)
        changed += int(found[1]) if found else 0
        status = p.returncode
        if status:
            break
    return status, output, changed
