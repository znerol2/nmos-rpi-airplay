"""The PipeWire build stops when a patch is rejected, applies with fuzz or is already applied."""

import glob
import os
import subprocess

import pytest

from buildfix import SCRIPTS, fake_tools, old_side_tree

PATCHES = os.path.join(SCRIPTS, "patches")
BUILD_SCRIPT = os.path.join(PATCHES, "build-libpipewire-patched.sh")
FIRST_PATCH = glob.glob(os.path.join(PATCHES, "pipewire-b71b9072-*.patch"))[0]
RESULT = "root/usr/lib/aarch64-linux-gnu/libpipewire-0.3.so.0.1402.0"

# Stand-ins for the source unpacking and the build tools. The unpack step copies the tree in
# $FIXTURE_TREE to where dpkg-source would put it.
FAKES = {
    "dpkg-source": 'cp -r "$FIXTURE_TREE" "$3"',
    "meson": "mkdir -p build",
    "ninja": "mkdir -p build/src/pipewire build/spa/plugins/alsa\n"
    "touch build/src/pipewire/libpipewire-0.3.so.0.1402.0 build/spa/plugins/alsa/libspa-alsa.so",
    "strip": 'cp "$4" "$3"',
}


def run_build(tmp_path, tree):
    """Runs the build in tmp_path. The same tree is already in the work folder, as if an earlier
    build had left it."""
    work = tmp_path / "work"
    work.mkdir()
    subprocess.run(["cp", "-r", str(tree), str(work / "pipewire-1.4.2")], check=True)
    (tmp_path / "root" / "usr" / "lib" / "aarch64-linux-gnu" / "spa-0.2" / "alsa").mkdir(
        parents=True
    )
    path = fake_tools(tmp_path / "bin", **FAKES)
    env = dict(os.environ, PATH=path, WORK=str(work), FIXTURE_TREE=str(tree))
    command = ["sh", BUILD_SCRIPT, str(tmp_path / "inputs"), str(tmp_path / "root")]
    result = subprocess.run(command, env=env, capture_output=True, text=True)
    return result, tmp_path


def source_tree(tmp_path):
    tree = tmp_path / "tree"
    old_side_tree(str(tree), FIRST_PATCH)
    return tree, tree / "src" / "pipewire" / "impl-node.c"


# A changed line the patch removes is rejected. A changed first context line would apply with
# fuzz under the default patch settings.
@pytest.mark.parametrize(
    "old, new",
    [
        ("state[0];", "state[1];"),
        ("static inline void activate_target(", "static inline void activate_other("),
    ],
    ids=["rejected", "fuzz"],
)
def test_patch_that_does_not_apply_cleanly_stops_the_build(tmp_path, old, new):
    tree, node = source_tree(tmp_path)
    node.write_text(node.read_text().replace(old, new))
    result, work = run_build(tmp_path, tree)
    assert result.returncode != 0
    assert not (work / RESULT).exists(), "the build went on after a patch problem"


def test_patch_that_is_already_applied_stops_the_build(tmp_path):
    tree, _ = source_tree(tmp_path)
    subprocess.run(["patch", "-p1", "-d", str(tree), "-i", FIRST_PATCH], check=True)
    result, work = run_build(tmp_path, tree)
    assert result.returncode != 0
    assert not (work / RESULT).exists(), "the build went on with a patch that was already applied"
