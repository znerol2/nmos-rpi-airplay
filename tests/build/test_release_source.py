"""release/build.sh builds only from the committed source."""

import glob
import os
import shutil
import subprocess

from buildfix import REPO, commit_files, fake_tools

WORK = "/tmp/release-work"
PROFILE = "release/wpconf/wireplumber.conf.d/gateway.conf"


def source_repository(folder):
    """A repository with the files that the build copies before its first download. Python's
    caches in the working tree stay out, as git leaves them out of a real checkout."""
    caches = shutil.ignore_patterns("__pycache__")
    shutil.copytree(os.path.join(REPO, "release"), os.path.join(folder, "release"), ignore=caches)
    os.makedirs(os.path.join(folder, "scripts"))
    os.makedirs(os.path.join(folder, "nmos"))
    for name in ("ansible", "setup", "status"):
        shutil.copytree(os.path.join(REPO, name), os.path.join(folder, name), ignore=caches)
    for path in glob.glob(os.path.join(REPO, "scripts", "*")):
        if os.path.isfile(path):
            shutil.copy(path, os.path.join(folder, "scripts"))
    for path in glob.glob(os.path.join(REPO, "nmos", "*.py")):
        shutil.copy(path, os.path.join(folder, "nmos"))
    commit_files(folder, {})
    return folder


def build(tmp_path, source):
    """Runs the build until its first download, which the fake curl refuses."""
    calls = tmp_path / "calls"
    path = fake_tools(tmp_path / "bin", curl=f'echo curl >>"{calls}"\nexit 1')
    command = ["sh", os.path.join(source, "release", "build.sh"), str(tmp_path / "out")]
    result = subprocess.run(
        command, env=dict(os.environ, PATH=path), capture_output=True, text=True
    )
    return result, calls.exists()


def test_an_untracked_file_stays_out_of_the_release(tmp_path):
    source = source_repository(tmp_path / "source")
    extra = source / "release" / "wpconf" / "wireplumber.conf.d" / "extra.conf"
    extra.write_text("wireplumber.profiles = {}\n")
    result, downloaded = build(tmp_path, source)
    assert downloaded, result.stderr
    profiles = os.path.join(WORK, "release", "wpconf", "wireplumber.conf.d")
    assert sorted(os.listdir(profiles)) == ["gateway.conf"]
    modules = os.listdir(os.path.join(WORK, "release", "nmos"))
    assert "adapter.py" in modules and "clock_worker.py" in modules
    assert not [name for name in modules if name.startswith("mock_")]


def test_a_tree_with_uncommitted_changes_stops_the_build(tmp_path):
    source = source_repository(tmp_path / "source")
    with open(source / PROFILE, "a") as f:
        f.write("# changed\n")
    result, downloaded = build(tmp_path, source)
    assert result.returncode != 0
    assert "uncommitted changes" in result.stderr
    assert not downloaded


def test_the_release_holds_the_playbooks_and_the_setup_page(tmp_path):
    source = source_repository(tmp_path / "source")
    result, downloaded = build(tmp_path, source)
    assert downloaded, result.stderr
    release = os.path.join(WORK, "release")
    assert os.path.isfile(os.path.join(release, "ansible", "apply.yml"))
    assert os.path.isfile(os.path.join(release, "setup", "forms.py"))


BUILD_SCRIPTS = {
    "build-airplay.sh",
    "build-common.sh",
    "build-rtp-rx.sh",
    "build-snd-bcm2835.sh",
}


def test_the_release_holds_the_scripts_the_board_runs_and_no_build_script(tmp_path):
    source = source_repository(tmp_path / "source")
    result, downloaded = build(tmp_path, source)
    assert downloaded, result.stderr
    shipped = set(os.listdir(os.path.join(WORK, "release", "scripts")))
    in_repository = {p.name for p in (source / "scripts").iterdir() if p.is_file()}
    assert not shipped & BUILD_SCRIPTS
    assert in_repository - BUILD_SCRIPTS == shipped
    for name in ("aes67-gateway-run.sh", "aes67-session-hook.sh", "aes67_identity.py"):
        assert name in shipped
