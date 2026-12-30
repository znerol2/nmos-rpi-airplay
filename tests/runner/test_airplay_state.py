"""scripts/aes67-airplay-state.sh keeps the AirPlay sender's state in a file for the settings page.
shairport-sync's play hooks and the AirPlay run script call it."""

import os
import shutil
import signal
import stat
import subprocess
import time

import pytest

from helpers import REPO

SCRIPTS = os.path.join(REPO, "scripts")
STATE = os.path.join(SCRIPTS, "aes67-airplay-state.sh")
# The hook and the run script keep the runtime folder as a fixed path.
RUNTIME = "/run/aes67-gateway"


def run_state(folder, state, name):
    env = dict(os.environ, S=str(folder), SPS_CLIENT_NAME=name)
    return subprocess.run(["sh", STATE, state], env=env, capture_output=True, text=True)


def read_state(folder):
    return (folder / "airplay-state").read_text()


@pytest.fixture
def runtime():
    """The runtime folder of the hook, with its work folder and none of the files these tests
    write."""
    os.makedirs(RUNTIME + "/work/gateway", exist_ok=True)
    yield RUNTIME
    for name in ("airplay-state", "airplay.env"):
        if os.path.exists(f"{RUNTIME}/{name}"):
            os.remove(f"{RUNTIME}/{name}")


def test_playing_holds_the_name_without_control_characters_and_idle_holds_none(tmp_path):
    assert run_state(tmp_path, "playing", "Stu\x1b[31mdio\tiPad\n").returncode == 0
    assert read_state(tmp_path) == "state=playing\nname=Stu[31mdioiPad\n"
    assert run_state(tmp_path, "idle", "Studio iPad").returncode == 0
    assert read_state(tmp_path) == "state=idle\nname=\n"
    assert stat.S_IMODE(os.stat(tmp_path / "airplay-state").st_mode) == 0o644
    assert os.listdir(tmp_path) == ["airplay-state"]


def test_the_name_is_at_most_64_bytes(tmp_path):
    run_state(tmp_path, "playing", "n" * 100)
    assert read_state(tmp_path) == "state=playing\nname=" + "n" * 64 + "\n"


def test_the_session_hook_writes_playing_before_it_waits_for_the_stream(runtime):
    hook = os.path.join(SCRIPTS, "aes67-session-hook.sh")
    env = dict(os.environ, SPS_CLIENT_NAME="Studio iPad")
    # With no graph, the hook would wait 10 s for a stream; the state comes before that wait.
    process = subprocess.Popen([hook], env=env, start_new_session=True)
    try:
        for _ in range(50):
            if os.path.exists(runtime + "/airplay-state"):
                break
            time.sleep(0.1)
        else:
            pytest.fail("the hook wrote no AirPlay state within 5 s")
        with open(runtime + "/airplay-state") as f:
            assert f.read() == "state=playing\nname=Studio iPad\n"
    finally:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait()


def generated_config(tmp_path):
    files = os.path.join(SCRIPTS, "aes67-run-airplay-files.sh")
    work = tmp_path / "work"
    os.makedirs(work)
    env = dict(os.environ, S=str(tmp_path), W=str(work), ROOT="/root", R="/release", INST="p")
    env.update(AIRPLAY_NAME="Gateway", AIRPLAY_IF="")
    command = f". {files}; pw_env() {{ echo A=1; }}; write_airplay_files"
    subprocess.run(["sh", "-c", command], env=env, check=True)
    return (work / "shairport.conf").read_text()


def test_the_generated_config_runs_the_state_script_after_play_ends(tmp_path):
    config = generated_config(tmp_path)
    assert 'run_this_after_play_ends = "/release/scripts/aes67-airplay-state.sh idle";' in config


def test_the_run_script_writes_idle_before_it_starts_shairport_sync(tmp_path, runtime):
    release = tmp_path / "release"
    os.makedirs(release / "scripts")
    os.makedirs(release / "bin")
    for name in ("aes67-airplay-run.sh", "aes67-airplay-state.sh"):
        shutil.copy(os.path.join(SCRIPTS, name), release / "scripts")
    program = release / "bin" / "shairport-sync"
    program.write_text(f"#!/bin/sh\ncp {runtime}/airplay-state {tmp_path}/seen\n")
    program.chmod(0o755)
    open(runtime + "/airplay.env", "w").close()
    subprocess.run(["sh", str(release / "scripts" / "aes67-airplay-run.sh")], check=True)
    assert (tmp_path / "seen").read_text() == "state=idle\nname=\n"


def run_volume(folder, value):
    env = dict(os.environ, S=str(folder))
    return subprocess.run(["sh", STATE, "volume", value], env=env, capture_output=True, text=True)


def test_volume_writes_its_own_file_with_mode_0644(tmp_path):
    assert run_volume(tmp_path, "-12.50").returncode == 0
    assert (tmp_path / "airplay-volume").read_text() == "volume_db=-12.50\n"
    assert stat.S_IMODE(os.stat(tmp_path / "airplay-volume").st_mode) == 0o644
    assert os.listdir(tmp_path) == ["airplay-volume"]


def test_a_volume_that_is_not_a_number_exits_2_and_keeps_the_file(tmp_path):
    run_volume(tmp_path, "-12.50")
    assert run_volume(tmp_path, "loud").returncode == 2
    assert (tmp_path / "airplay-volume").read_text() == "volume_db=-12.50\n"


def test_idle_removes_the_volume_file(tmp_path):
    (tmp_path / "airplay-volume").write_text("volume_db=-12.50\n")
    run_state(tmp_path, "idle", "")
    assert not (tmp_path / "airplay-volume").exists()


def test_the_generated_config_runs_the_volume_hook_in_the_general_group(tmp_path):
    config = generated_config(tmp_path)
    general = config.split("general = {")[1].split("};")[0]
    assert 'run_this_when_volume_is_set = "/release/scripts/aes67-airplay-state.sh volume ";' in (
        general
    )
