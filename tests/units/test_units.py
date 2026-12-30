"""The gateway's units under systemd: restarts with PTP, a stop of the AirPlay receiver, exit
status 2, the namespace retry and nqptp, the clock of the AirPlay receiver."""

import os
import shutil
import subprocess
import time

import yaml

from systemd_fakes import CONFIG, STEER, fake_lines, show, systemctl, wait_until, write
from helpers import REPO


def active(unit):
    return show(unit, "ActiveState") == "active"


def test_a_ptp4l_crash_brings_the_gateway_back(fakes):
    systemctl("start", "aes67-gateway")
    first = show("aes67-gateway", "MainPID")
    systemctl("kill", "-s", "KILL", "aes67-ptp")
    assert wait_until(lambda: not active("aes67-gateway"), 5)

    def back():
        return active("aes67-gateway") and show("aes67-gateway", "MainPID") != first

    assert wait_until(back, 20), systemctl("status", "aes67-gateway", check=False).stdout
    assert active("aes67-netns")


def test_a_stop_of_the_airplay_receiver_starts_nothing_as_root(fakes):
    systemctl("start", "aes67-gateway")
    assert wait_until(lambda: active("aes67-airplay"), 5)
    systemctl("stop", "aes67-airplay")
    time.sleep(2)
    assert not active("shairport-sync")
    assert not fake_lines("live shairport-sync")
    assert show("aes67-airplay", "ExecStopPost") == ""


def test_the_audio_units_have_a_sandbox_that_leaves_real_time_audio_alone(units):
    for name in ("aes67-gateway", "aes67-airplay"):
        assert show(name, "NoNewPrivileges") == "yes", name
        assert show(name, "PrivateTmp") == "yes", name
        assert show(name, "ProtectHome") == "yes", name
        assert show(name, "ProtectSystem") == "full", name
        assert show(name, "ProtectKernelTunables") == "yes", name
        assert show(name, "PrivateDevices") == "no", name
        assert show(name, "RestrictRealtime") == "no", name
        assert show(name, "MemoryDenyWriteExecute") == "no", name


def uid_of(pid):
    with open(f"/proc/{pid}/status") as f:
        return next(int(line.split()[1]) for line in f if line.startswith("Uid:"))


def test_the_airplay_receiver_starts_nqptp_and_nqptp_does_not_run_as_root(fakes):
    systemctl("start", "aes67-gateway")
    assert wait_until(lambda: active("aes67-airplay"), 5)
    assert active("aes67-nqptp")
    assert uid_of(show("aes67-nqptp", "MainPID")) != 0


def test_stopping_nqptp_stops_the_airplay_receiver(fakes):
    systemctl("start", "aes67-gateway")
    assert wait_until(lambda: active("aes67-airplay"), 5)
    systemctl("stop", "aes67-nqptp")
    assert wait_until(lambda: not active("aes67-airplay"), 5)


def test_a_setting_it_cant_use_isnt_restarted(fakes):
    write(f"{STEER}/mode", "exit2\n", 0o644)
    systemctl("start", "--no-block", "aes67-gateway")
    assert wait_until(lambda: show("aes67-gateway", "ActiveState") == "failed", 10)
    time.sleep(7)
    assert show("aes67-gateway", "NRestarts") == "0"
    assert len(fake_lines("runner start")) == 1


def test_the_namespace_unit_tries_again(fakes):
    write(f"{STEER}/netns-fails", "", 0o644)
    systemctl("start", "--no-block", "aes67-netns")
    assert wait_until(lambda: fake_lines("netns failed"), 5)
    os.unlink(f"{STEER}/netns-fails")
    assert wait_until(lambda: active("aes67-netns"), 10)


def test_a_failed_first_start_of_the_namespace_unit_still_brings_up_ptp4l_and_the_gateway(fakes):
    # As at a boot, where multi-user.target starts all three and the cable comes late.
    write(f"{STEER}/netns-fails", "", 0o644)
    systemctl("start", "--no-block", "aes67-netns", "aes67-ptp", "aes67-gateway")
    assert wait_until(lambda: fake_lines("netns failed"), 5)
    os.unlink(f"{STEER}/netns-fails")
    assert wait_until(lambda: active("aes67-netns"), 10)
    assert wait_until(lambda: active("aes67-ptp") and active("aes67-gateway"), 10)


def test_only_ptp4l_may_use_its_read_write_socket():
    with open(os.path.join(REPO, "scripts", "aes67-ptp4l.conf")) as f:
        options = dict(line.split(None, 1) for line in f if line.startswith("uds_"))
    assert options["uds_file_mode"].strip() == "0600"
    assert options["uds_ro_file_mode"].strip() == "0666"


def ptp4l_option(name):
    with open(os.path.join(REPO, "scripts", "aes67-ptp4l.conf")) as f:
        options = dict(line.split(None, 1) for line in f if line[:1].isalpha())
    return options.get(name, "").strip()


def test_a_loss_of_sync_alone_takes_the_port_out_of_slave():
    assert ptp4l_option("syncReceiptTimeout") == "3"


def test_the_utc_offset_until_a_grandmaster_announces_one_is_written_out():
    assert ptp4l_option("utc_offset") == "37"


def test_the_tuning_units_run_as_dynamic_users_with_only_the_capability_they_need(units):
    names = ("aes67-irq-cpus", "aes67-vchiq-prio", "aes67-kworker-prio")
    for name in names:
        shutil.copy(f"{REPO}/scripts/{name}.service", "/etc/systemd/system/")
    systemctl("daemon-reload")
    for name in names:
        assert show(name, "DynamicUser") == "yes", name
        assert show(name, "AmbientCapabilities") == "cap_sys_nice", name
        assert show(name, "CapabilityBoundingSet") == "cap_sys_nice", name


def test_the_gateways_one_root_line_stays():
    # The gateway starts the AirPlay receiver through a systemctl call that its own user may not
    # make. The receiver has no root line.
    line = "ExecStartPost=+/usr/bin/systemctl --no-block start aes67-airplay"
    with open(f"{REPO}/scripts/aes67-gateway.service") as f:
        assert any(text.startswith(line) for text in f.read().splitlines())
    with open(f"{REPO}/scripts/aes67-airplay.service") as f:
        lines = [t for t in f.read().splitlines() if t.startswith("Exec")]
    assert not [t for t in lines if "+" in t.split("=", 1)[1][:2]]


def restart_command():
    """The command of the restart role: it runs in aes67-apply.service, which starts before the
    namespace unit."""
    with open(f"{REPO}/ansible/roles/restart/tasks/main.yml") as f:
        tasks = yaml.safe_load(f)
    return next(task["ansible.builtin.shell"]["cmd"] for task in tasks if "Restart" in task["name"])


def test_a_unit_that_runs_before_the_namespace_unit_restarts_it_without_waiting(fakes):
    write(
        "/etc/systemd/system/fake-apply.service",
        "[Unit]\nBefore=aes67-netns.service\n"
        f"[Service]\nType=oneshot\nExecStart=/bin/sh -c '{restart_command()}'\n",
        0o644,
    )
    systemctl("daemon-reload")
    start = time.time()
    # The apply starts the namespace unit as well, as at a boot, so the restart is a real one.
    systemctl("start", "--no-block", "aes67-netns")
    result = subprocess.run(
        ["systemctl", "start", "fake-apply"], capture_output=True, text=True, timeout=30
    )
    assert result.returncode == 0, result.stderr
    assert time.time() - start < 10
    os.unlink("/etc/systemd/system/fake-apply.service")


def failed_units():
    return systemctl("--failed", "--no-legend", "--plain", check=False).stdout


def test_without_an_identity_the_gateway_stays_off_and_nothing_fails(fakes):
    os.unlink(f"{CONFIG}/identity.env")
    systemctl("start", "aes67-gateway", check=False)
    time.sleep(2)
    for name in ("aes67-netns", "aes67-ptp", "aes67-gateway"):
        assert not active(name), name
    assert "aes67-" not in failed_units()
    assert not fake_lines("netns up")
