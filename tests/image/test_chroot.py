"""image/chroot.sh runs the playbook that is inside the release tarball, not the repository's."""

import os
import stat
import subprocess

from conftest import script

# Stands in for chroot: runs the command in the folder as if it were the image's root, and for
# apt-get and ansible-playbook, records what the playbook run sees.
FAKE_CHROOT = """#!/bin/sh
root=$1; shift
[ "$1" = env ] && shift
while [ "${1#*=}" != "$1" ]; do shift; done
case "$1" in
  apt-get) exit 0 ;;
  sh) cmd=$(printf %s "$3" | sed "s#/var/tmp#$root/var/tmp#g; s#ansible-playbook#$FAKE_PLAYBOOK#")
      exec sh -c "$cmd" ;;
esac
"""
FAKE_PLAYBOOK = """#!/bin/sh
cat marker >"$RECORD"
"""


def make_tarball(tmp_path):
    release = tmp_path / "release"
    (release / "ansible").mkdir(parents=True)
    (release / "ansible" / "marker").write_text("from the release\n")
    tarball = tmp_path / "release.tar.gz"
    subprocess.run(["tar", "-czf", str(tarball), "-C", str(release), "./ansible"], check=True)
    return tarball


def make_root(tmp_path):
    root = tmp_path / "root"
    for folder in ("etc", "var/tmp", "var/lib/apt/lists"):
        (root / folder).mkdir(parents=True)
    (root / "etc" / "resolv.conf").write_text("image\n")
    (root / "etc" / "machine-id").write_text("0123\n")
    return root


def write_tool(path, text):
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IXUSR)


def test_the_playbook_that_runs_is_the_releases_own(tmp_path):
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    write_tool(bin_dir / "chroot", FAKE_CHROOT)
    write_tool(tmp_path / "playbook", FAKE_PLAYBOOK)
    root, record = make_root(tmp_path), tmp_path / "record"
    env = {
        **os.environ,
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "FAKE_PLAYBOOK": str(tmp_path / "playbook"),
        "RECORD": str(record),
    }
    result = subprocess.run(
        ["sh", script("chroot.sh"), str(root), str(make_tarball(tmp_path))],
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode == 0, result.stderr
    assert record.read_text() == "from the release\n"
    assert os.listdir(root / "var" / "tmp") == []
