"""stress.py: the verdict under load, and the scheduling configs that the Pi must show."""

import pytest

import board
import stress
import stress_config
from acceptance import Verdict
from acceptance_fixtures import floor_sample, load


def test_a_clean_run_under_load_passes():
    v = stress.judge(floor_sample(), load(), "mix")
    assert v.status == "PASS", v.invalid + v.failed


@pytest.mark.parametrize(
    "sample, load_state",
    [
        (floor_sample(), load(load1=0.05)),  # the load did not reach the Pi
        (floor_sample(xr_end=None), load()),  # no sink counter
        (floor_sample(), load(codes=[None, None, None, 0])),  # a generator ended
        (floor_sample(), load(codes=[None, None])),  # two generators never started
        (floor_sample(), load(work=[40, 0, 300, None])),  # every pull failed
        (floor_sample(), load(loops=0)),  # the busy loops never ran
        (floor_sample(), load(loops=3)),  # one busy loop is missing
        (floor_sample(), load(left=2)),  # busy loops outlived the run
        (floor_sample(), load(left=None)),  # the clean-up could not be checked
    ],
    ids=[
        "no load on the Pi",
        "missing sink counter",
        "generator ended",
        "generators missing",
        "failing ssh generator",
        "no busy loops",
        "a busy loop missing",
        "load left behind",
        "clean-up unknown",
    ],
)
def test_a_load_run_without_its_evidence_is_invalid(sample, load_state):
    assert stress.judge(sample, load_state, "mix").status == "INVALID"


@pytest.mark.parametrize(
    "sample",
    [floor_sample(xr_end=2)],
    ids=["sink xrun"],
)
def test_a_missed_limit_under_load_is_fail(sample):
    assert stress.judge(sample, load(), "mix").status == "FAIL"


VCHIQ_TS = "".join(f"{thread} TS -\n" for thread in stress_config.VCHIQ_THREADS)
PINON = (
    "irq 0-1\nsshd 0-1\nNetworkManager 0-1\nuser-systemd 0-1\npipewire 0-3\nrtp_rx 0-3\n" + VCHIQ_TS
)


@pytest.mark.parametrize(
    "readback, applied",
    [
        (PINON + "unit-cron.service 0-1\n", True),
        (PINON.replace("sshd 0-1", "sshd 0-3"), False),
        (PINON + "unit-cron.service 0-3\n", False),
        ("", False),
    ],
    ids=["applied", "one process not pinned", "one installed unit not pinned", "nothing read"],
)
def test_a_config_counts_only_when_the_pi_shows_it(monkeypatch, readback, applied):
    monkeypatch.setattr(stress_config, "sudo", lambda command: "")
    monkeypatch.setattr(stress_config, "read", lambda command: readback)
    if applied:
        assert stress_config.config("pinon")["sshd"] == "0-1"
    else:
        with pytest.raises(board.EvidenceError):
            stress_config.config("pinon")


def test_a_failed_restore_makes_the_result_invalid(monkeypatch):
    def broken(name):
        raise board.EvidenceError("sudo failed (exit 1)")

    monkeypatch.setattr(stress, "config", broken)
    v = Verdict()
    stress.restore_config(v)
    assert v.status == "INVALID"


@pytest.mark.parametrize("sync_state, restored", [("FF 50", True), ("TS -", False)])
def test_vanilla_puts_back_each_vchiq_thread_as_it_was(monkeypatch, sync_state, restored):
    booted = dict.fromkeys(stress_config.VCHIQ_THREADS, "TS -") | {"vchiq-sync/0": "FF 50"}
    readback = VCHIQ_TS.replace("vchiq-sync/0 TS -", f"vchiq-sync/0 {sync_state}")
    commands = []
    monkeypatch.setattr(stress_config, "BOOTED", booted)
    monkeypatch.setattr(stress_config, "sudo", commands.append)
    monkeypatch.setattr(stress_config, "read", lambda command: readback)
    if restored:
        stress_config.config("vanilla")
    else:
        with pytest.raises(board.EvidenceError):
            stress_config.config("vanilla")
    assert "chrt -f -p 50 $(pgrep -x -o vchiq-sync/0)" in commands[0]
    assert "chrt -o -p 0 $(pgrep -x -o vchiq-slot/0)" in commands[0]
