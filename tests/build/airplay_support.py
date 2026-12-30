"""What the AirPlay build tests share: small upstream repositories with the pinned commits, fake
build tools, and runs of scripts/build-airplay.sh and release/build.sh against them."""

import os
import re
import shutil
import subprocess

from buildfix import SCRIPTS, commit_files, fake_tools, old_side_tree
from test_release_source import source_repository

PATCHES = os.path.join(SCRIPTS, "patches")
VOLUME_PATCH = os.path.join(PATCHES, "shairport-sync-5.6.3-initial-volume.patch")
NAME_PATCH = os.path.join(PATCHES, "shairport-sync-5.6.3-client-name.patch")
# The tools of the build, which only make the files that the next step looks for.
BUILD_TOOLS = {
    "autoreconf": "printf '#!/bin/sh\\n' >configure\nchmod +x configure",
    "make": 'touch "$(basename "$PWD")"',
}
LDD = """case $1 in
  *aes67-nmos) echo "libcpprest.so.2.10 => $LIBS/libcpprest.so.2.10 (0x1)" ;;
  *) echo "libssl.so.3 => $LIBS/libssl.so.3 (0x1)"
     echo "libc.so.6 => $LIBS/libc.so.6 (0x2)"
     echo "libz.so.1 => $LIBS/libz.so.1 (0x3)" ;;
esac"""
# The two libraries that the programs link against directly. libz comes in through them.
READELF = """echo "Dynamic section at offset 0x1 contains 2 entries:"
echo " 0x0000000000000001 (NEEDED)             Shared library: [libssl.so.3]"
echo " 0x0000000000000001 (NEEDED)             Shared library: [libc.so.6]"
"""
# A release build without its downloads. The libraries are in $LIBS. The fake dpkg names the
# package "pkg-" and the library name up to its first dot.
RELEASE_TOOLS = {
    **BUILD_TOOLS,
    "cc": 'while [ $# -gt 0 ]; do [ "$1" != -o ] || out=$2; shift; done\ntouch "$out"',
    "dpkg-deb": (
        'mkdir -p "$3/usr/share/wireplumber"\n' 'touch "$3/usr/share/wireplumber/wireplumber.conf"'
    ),
    "ldd": LDD,
    "readelf": READELF,
    "dpkg": 'case $2 in *"$UNOWNED") exit 1 ;; esac\n'
    'echo "pkg-$(basename "$2" | cut -d. -f1):arm64: $2"',
    "dpkg-query": 'echo "$4 1.0"',
}
# Other build steps of the release, which these tests leave out.
RELEASE_STUBS = {
    "scripts/build-rtp-rx.sh": "",
    "scripts/build-snd-bcm2835.sh": "",
    "scripts/patches/build-libpipewire-patched.sh": "",
    "nmos/build/build-nmoscpp-container.sh": "",
    "nmos/build/rebuild-node.sh": 'mkdir -p "$OUT/build"\ntouch "$OUT/build/aes67-nmos"\n',
    "release/stage-debs.txt": "",
    "release/build-inputs.txt": "",
}


def upstream_repositories(folder, broken=None):
    """Small repositories in place of the two upstream ones. The shairport-sync one holds the
    lines that the two patches change, and the text `broken`, if given, is changed so that the
    patch that needs it fails. Returns the commit of each."""
    commits = {"nqptp": commit_files(folder / "nqptp.git", {"README": "nqptp\n"})}
    shairport = folder / "shairport-sync.git"
    old_side_tree(str(shairport), VOLUME_PATCH)
    # The second patch's lines follow the first one's, as in player.c.
    old_side_tree(str(folder / "name-side"), NAME_PATCH)
    player = shairport / "player.c"
    with open(player, "a") as f:
        f.write((folder / "name-side" / "player.c").read_text())
    if broken:
        player.write_text(player.read_text().replace(broken, "other(conn);"))
    commits["shairport-sync"] = commit_files(shairport, {})
    return commits


def pinned(commits):
    """The text of scripts/build-common.sh with the commits of the small repositories."""
    with open(os.path.join(SCRIPTS, "build-common.sh")) as f:
        text = f.read()
    for name, commit in commits.items():
        variable = name.upper().replace("-", "_") + "_COMMIT"
        text = re.sub(rf"^{variable}=.*$", f"{variable}={commit}", text, flags=re.M)
    return text


def environment(hub, bin_folder):
    """Makes git fetch the upstream repositories from the folder of small ones."""
    return dict(
        os.environ,
        PATH=bin_folder,
        GIT_CONFIG_COUNT="1",
        GIT_CONFIG_KEY_0=f"url.{hub}/.insteadOf",
        GIT_CONFIG_VALUE_0="https://github.com/mikebrady/",
    )


def run_build_script(tmp_path, broken=None):
    """Runs scripts/build-airplay.sh with the pins of the small repositories. Returns the result
    and the build folder."""
    commits = upstream_repositories(tmp_path / "hub", broken)
    scripts = tmp_path / "scripts"
    os.makedirs(scripts / "patches")
    shutil.copy(os.path.join(SCRIPTS, "build-airplay.sh"), scripts)
    shutil.copy(VOLUME_PATCH, scripts / "patches")
    shutil.copy(NAME_PATCH, scripts / "patches")
    (scripts / "build-common.sh").write_text(pinned(commits))
    path = fake_tools(tmp_path / "bin", **BUILD_TOOLS)
    command = ["sh", str(scripts / "build-airplay.sh"), str(tmp_path / "build")]
    result = subprocess.run(
        command, env=environment(tmp_path / "hub", path), capture_output=True, text=True
    )
    return result, tmp_path / "build"


def release_source(tmp_path, commits):
    """A repository of the release scripts with the small pins and the other steps left out."""
    source = source_repository(tmp_path / "source")
    shutil.copytree(PATCHES, source / "scripts" / "patches", dirs_exist_ok=True)
    os.makedirs(source / "nmos" / "build")
    files = dict(RELEASE_STUBS, **{"scripts/build-common.sh": pinned(commits)})
    commit_files(source, files)
    return source


def run_release_build(tmp_path, unowned="/no-such-library"):
    """Runs the release build. dpkg finds no package for the library whose path ends in unowned."""
    commits = upstream_repositories(tmp_path / "hub")
    source = release_source(tmp_path, commits)
    libraries = tmp_path / "libraries"
    os.makedirs(libraries)
    for name in ("libcpprest.so.2.10", "libssl.so.3", "libc.so.6", "libz.so.1"):
        (libraries / name).write_text(name)
    path = fake_tools(tmp_path / "bin", **RELEASE_TOOLS)
    env = dict(environment(tmp_path / "hub", path), LIBS=str(libraries), UNOWNED=unowned)
    command = ["sh", str(source / "release" / "build.sh"), str(tmp_path / "out")]
    result = subprocess.run(command, env=env, capture_output=True, text=True)
    return result, commits
