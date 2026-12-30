"""The commands the tools run: the AirPlay switch with its retry, the load generators with their
clean-up, and the shell queries on the Pi. These run real child processes, with fakes on PATH."""

import glob
import os
import re
import subprocess
import time

import pytest

import acceptance
import board
import connect_cycles
import identity_check
import buffer_floor
import ptp_restart_check
import stress_config
import stress_load
import stress_pi
from acceptance import Verdict
from board import Proc, Run


@pytest.fixture
def quick_switch(monkeypatch):
    monkeypatch.setattr(connect_cycles, "SWITCH_TIMEOUT_SECONDS", 0.5)
    monkeypatch.setattr(connect_cycles, "RETRY_PAUSE_SECONDS", 0)


def test_a_switch_that_hangs_once_is_retried(tmp_path, monkeypatch, quick_switch):
    tried = tmp_path / "tried"
    command = f"if [ -e {tried} ]; then echo switched; else touch {tried}; exec sleep 5; fi"
    monkeypatch.setenv("AIRPLAY_CONNECT", f"sh -c '{command}'")
    run = connect_cycles.switch_output("AIRPLAY_CONNECT")
    assert (run.rc, run.out) == (0, "switched")


def test_a_switch_that_hangs_twice_counts_as_not_run(monkeypatch, quick_switch):
    monkeypatch.setenv("AIRPLAY_CONNECT", "sleep 5")
    run = connect_cycles.switch_output("AIRPLAY_CONNECT")
    assert (run.rc, run.err) == (-1, "timed out twice")


@pytest.fixture
def fake_ssh(tmp_path, monkeypatch):
    """An ssh that logs its arguments and exits with the code in the file `code`. pgrep -c
    commands print 0, as on a Pi where nothing of the run is left."""
    log, code = tmp_path / "ssh.log", tmp_path / "code"
    code.write_text("0")
    script = tmp_path / "ssh"
    script.write_text(
        f'#!/bin/sh\necho "$*" >> {log}\n'
        'case "$*" in *"pgrep -c"*) echo 0 ;; esac\n'
        f"exit $(cat {code})\n"
    )
    script.chmod(0o755)
    monkeypatch.setenv("PATH", f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    monkeypatch.setenv("PI_HOST", "192.0.2.1")
    return log, code


@pytest.mark.parametrize(
    "tool",
    [buffer_floor, ptp_restart_check, stress_pi],
    ids=["buffer floor", "ptp restart", "stress"],
)
def test_the_destination_in_pi_host_reaches_ssh_unchanged(fake_ssh, monkeypatch, tool):
    log, _ = fake_ssh
    monkeypatch.setenv("PI_HOST", "alice@my-pi")
    tool.ssh("true")
    assert log.read_text().split()[-2:] == ["alice@my-pi", "true"]


def test_shell_characters_in_pi_host_do_not_run_on_this_computer(fake_ssh, tmp_path, monkeypatch):
    log, _ = fake_ssh
    planted = tmp_path / "planted"
    monkeypatch.setenv("PI_HOST", f"pi;touch {planted}")
    started = stress_load.start_load("heavy-login", 60)
    time.sleep(1)
    stress_load.stop_load(started)
    assert not planted.exists()
    assert f"ConnectTimeout=8 pi;touch {planted} true" in log.read_text()


def test_the_identity_check_takes_pi_host_as_the_ssh_destination(fake_ssh, monkeypatch):
    log, _ = fake_ssh
    monkeypatch.setattr(identity_check, "HOST", "alice@my-pi")
    identity_check.ssh("true")
    assert log.read_text().split()[-2:] == ["alice@my-pi", "true"]


def live_members(group):
    """The processes of a process group that still run (zombies don't count)."""
    members = []
    for path in glob.glob("/proc/[0-9]*/stat"):
        try:
            with open(path) as f:
                state, _, pgrp = f.read().rsplit(")", 1)[1].split()[:3]
        except OSError:
            continue
        if int(pgrp) == group and state != "Z":
            members.append(path)
    return members


def run_logins(seconds):
    started = stress_load.start_load("heavy-login", 60)
    time.sleep(seconds)
    load = stress_load.read_load(started)
    load["left"] = stress_load.stop_load(started)
    return started, load


def test_stopping_the_load_ends_every_process_it_started(fake_ssh):
    log, _ = fake_ssh
    started, load = run_logins(1.5)
    deadline = time.monotonic() + 3
    while any(live_members(p.pid) for p in started["procs"]) and time.monotonic() < deadline:
        time.sleep(0.1)
    assert not any(live_members(p.pid) for p in started["procs"])
    assert load["codes"] == [None, None] and min(load["work"]) > 0, load
    assert f"pkill -f {stress_load.busy_loops(started['marker'])}" in log.read_text()
    assert load["left"] == 0


def test_each_load_run_marks_its_busy_loops_with_its_own_name(fake_ssh):
    log, _ = fake_ssh
    for _ in range(2):
        stress_load.stop_load(stress_load.start_load("cpu-hog", 60))
    assert len(set(re.findall(r"aes67-load-\w+", log.read_text()))) == 2


def test_the_loop_count_finds_the_busy_loops_and_not_their_shells():
    marker = "aes67-load-test"
    loops = stress_load.busy_loops(marker)
    launcher = subprocess.Popen(["sh", "-c", stress_load.hog_command(5, marker)])
    try:
        time.sleep(0.5)
        count = subprocess.run(["sh", "-c", f"pgrep -c -f {loops}"], capture_output=True, text=True)
    finally:
        subprocess.run(["sh", "-c", f"pkill -f {loops}"])
        launcher.wait(timeout=5)
    assert count.stdout.strip() == str(stress_load.HOG_WORKERS)


def test_login_loops_that_always_fail_are_no_load(fake_ssh):
    _, code = fake_ssh
    code.write_text("255")
    _, load = run_logins(1.5)
    v = Verdict()
    stress_load.check_load(v, load, "heavy-login")
    assert load["work"] == [0, 0]
    assert any("no command that worked" in why for why in v.invalid), v.invalid


@pytest.mark.parametrize(
    "ss_script, rc, peers",
    [
        (
            'echo "Recv-Q Send-Q Local Peer"; echo "0 0 10.0.0.2:7000 192.0.2.50:51000"',
            0,
            "192.0.2.50:51000",
        ),
        ("echo 'ss: permission denied' >&2; exit 1", 1, ""),
    ],
    ids=["one session", "ss failed"],
)
def test_the_session_query_fails_when_ss_fails(tmp_path, ss_script, rc, peers):
    done = run_with_fake(tmp_path, "ss", ss_script, connect_cycles.SESSIONS)
    assert (done.returncode != 0, done.stdout.strip()) == (rc != 0, peers)


def test_a_failed_unit_query_fails_the_readback(tmp_path):
    failing = "echo 'Failed to connect to bus' >&2; exit 1"
    assert run_with_fake(tmp_path, "systemctl", failing, stress_config.READ_UNITS).returncode != 0


def run_with_fake(tmp_path, name, script, command):
    """Runs a shell command with a fake program of this name first on PATH."""
    fake = tmp_path / name
    fake.write_text(f"#!/bin/sh\n{script}\n")
    fake.chmod(0o755)
    env = dict(os.environ, PATH=f"{tmp_path}{os.pathsep}{os.environ['PATH']}")
    return subprocess.run(["sh", "-c", command], capture_output=True, text=True, env=env)


def test_the_new_process_is_awaited_after_a_restart(monkeypatch):
    readings = iter(["100 5000 ptp4l", "", "100 5000 ptp4l", "250 9000 ptp4l"])
    monkeypatch.setattr(board.time, "sleep", lambda seconds: None)
    run = board.new_process(
        lambda command: Run(0, next(readings), ""), "ptp4l", Proc("100", "5000", "ptp4l")
    )
    assert run.out == "250 9000 ptp4l"
