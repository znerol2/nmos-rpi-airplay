"""One cycle of the status writer: the keys it writes, a source that fails, the packet rate and
the offset history."""

import copy
import json
import os

import pytest

import writer
from fake_gateway import FIXTURE, PMC_REPLY, run_cycles


def test_one_cycle_writes_the_fixtures_keys_and_values(gateway):
    status = run_cycles(gateway)
    expected = copy.deepcopy(FIXTURE)
    expected["written_boottime_s"] = status["written_boottime_s"]
    expected["ptp"]["offset_history_ns"] = [820]
    expected["sender"]["packets_per_s"] = None
    assert status == expected
    assert isinstance(status["written_boottime_s"], float)
    out = gateway.folder / "out"
    assert os.listdir(out) == ["status.json"]
    assert os.stat(out / "status.json").st_mode & 0o777 == 0o644


def test_with_the_adapter_down_its_keys_are_null_and_the_units_still_read(gateway):
    status = run_cycles(gateway, url="http://127.0.0.1:1/api/v1/status")
    assert status["ptp"]["state"] is None
    assert status["route"]["applied"] is None
    assert set(status["sender"].values()) == {None}
    assert status["gateway"]["unit"] == "active"
    assert status["airplay"]["unit"] == "active"
    assert status["ptp"]["port_state"] == "SLAVE"


@pytest.mark.parametrize(
    "reply",
    [["not", "an", "object"], {"ptp": [], "sender": {}, "receiver": {}, "route": {}}],
    ids=["a list", "a group of the wrong type"],
)
def test_an_adapter_reply_of_the_wrong_shape_leaves_only_its_keys_null(gateway, reply):
    gateway.adapter = reply
    status = run_cycles(gateway)
    assert status["ptp"]["state"] is None
    assert set(status["sender"].values()) == {None}
    assert status["gateway"]["unit"] == "active"
    assert status["ptp"]["port_state"] == "SLAVE"


def test_an_adapter_packet_total_of_the_wrong_type_is_reported_and_leaves_its_keys_null(
    gateway, capsys
):
    gateway.adapter["sender"]["packets"] = "many"
    status = run_cycles(gateway, count=2)
    assert set(status["sender"].values()) == {None}
    assert "adapter:" in capsys.readouterr().err


def test_a_source_past_the_deadline_gives_null(gateway):
    gateway.program("systemctl", "exec sleep 10\n")
    status = run_cycles(gateway)
    assert status["gateway"]["unit"] is None
    assert status["airplay"]["unit"] is None
    assert status["board"]["eth_speed_mbps"] == 100


def test_a_systemctl_without_states_logs_its_exit_status_and_message(gateway, capsys):
    gateway.program("systemctl", "echo 'Failed to connect to bus: Permission denied' >&2\nexit 1\n")
    status = run_cycles(gateway)
    assert status["gateway"]["unit"] is None
    message = "systemd: systemctl exited with 1: Failed to connect to bus: Permission denied"
    assert message in capsys.readouterr().err


def test_a_failing_pmc_nulls_the_port_and_adds_a_null_offset(gateway):
    args = gateway.args(gateway.url)
    memory = writer.new_memory()
    writer.cycle(args, 127, memory)
    gateway.write("pmc.fails", "")
    writer.cycle(args, 127, memory)
    with open(gateway.folder / "out" / "status.json") as f:
        ptp = json.load(f)["ptp"]
    assert ptp["port_state"] is None
    assert ptp["offset_ns"] is None
    assert ptp["mean_path_delay_ns"] is None
    assert ptp["offset_history_ns"] == [820, None]
    assert ptp["state"] == "valid"


def test_an_offset_ptp4l_has_not_measured_yet_is_null(gateway):
    """ptp4l reports the lowest TimeInterval, which pmc prints as -2^47 ns."""
    unmeasured = PMC_REPLY.replace("820.0", "-140737488355328.0").replace(
        "34200.0", "-140737488355328.0"
    )
    gateway.write("pmc.out", unmeasured)
    ptp = run_cycles(gateway)["ptp"]
    assert ptp["offset_ns"] is None
    assert ptp["mean_path_delay_ns"] is None
    assert ptp["offset_history_ns"] == [None]
    assert ptp["port_state"] == "SLAVE"


def test_two_cycles_give_the_packet_rate(gateway, monkeypatch):
    args = gateway.args(gateway.url)
    memory = writer.new_memory()
    for now, packets in ((100.0, 50000), (105.0, 55000)):
        monkeypatch.setattr(writer, "boottime", lambda: now)
        gateway.adapter["sender"]["packets"] = packets
        writer.cycle(args, 127, memory)
    with open(gateway.folder / "out" / "status.json") as f:
        status = json.load(f)
    assert status["sender"]["packets_per_s"] == 1000.0
    assert status["receiver"]["packets_per_s"] is None


def test_a_total_that_drops_gives_no_rate(gateway):
    args = gateway.args(gateway.url)
    memory = writer.new_memory()
    writer.cycle(args, 127, memory)
    gateway.adapter["sender"]["packets"] = 10
    writer.cycle(args, 127, memory)
    with open(gateway.folder / "out" / "status.json") as f:
        assert json.load(f)["sender"]["packets_per_s"] is None


def test_the_history_keeps_the_last_60_offsets(gateway):
    status = run_cycles(gateway, count=61)
    assert status["ptp"]["offset_history_ns"] == [820] * 60


def test_a_failed_domain_read_at_start_exits(gateway):
    gateway.write("config/settings.json", '{"aes67_ptp_domain": 300}\n')
    with pytest.raises(SystemExit) as stop:
        writer.main(gateway.argv(gateway.url))
    assert "aes67_ptp_domain" in str(stop.value.code)
