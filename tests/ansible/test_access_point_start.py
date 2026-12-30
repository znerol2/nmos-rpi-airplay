"""The access-point role's changes at run time: when the connection reloads and comes up, the
retries of a start that fails, and the firewall file."""

from access_point_run import (
    FIREWALL,
    SETUP,
    UP,
    run,  # noqa: F401 (run is a fixture)
)


def test_the_connection_reloads_and_comes_up_after_a_change_only(run):
    assert run.apply(SETUP)[0] == 0
    assert run.calls().count(UP) == 1
    assert run.calls().index("nmcli connection reload") < run.calls().index(UP)
    calls = run.calls()
    status, output, changed = run.apply(SETUP)
    assert (status, changed) == (0, 0), output
    assert run.calls() == calls


def test_networkmanager_not_running_is_no_failure_and_no_start(run, monkeypatch):
    # nmcli exits with 8 then, as at the first boot, where NetworkManager reads the file later.
    monkeypatch.setenv("NMCLI_EXIT", "8")
    status, output, _ = run.apply(SETUP)
    assert status == 0, output
    assert UP not in run.calls()


def test_a_start_that_fails_at_first_is_tried_again_and_never_fails_the_apply(run, monkeypatch):
    monkeypatch.setenv("NMCLI_UP_FAILS", "2")
    status, output, _ = run.apply(SETUP)
    assert status == 0, output
    assert run.calls().count(UP) == 3


def test_a_start_that_never_works_ends_after_five_retries_and_leaves_it_to_autoconnect(
    run, monkeypatch
):
    monkeypatch.setenv("NMCLI_UP_FAILS", "99")
    status, output, _ = run.apply(SETUP)
    assert status == 0, output
    assert run.calls().count(UP) == 6
    assert "nmcli could not start aes67-ap" in output


def test_the_firewall_file_follows_the_page_and_loads_through_its_unit(run):
    assert run.apply()[0] == 0
    with open(FIREWALL) as f:
        assert "udp sport" not in f.read()
    assert run.calls().count("systemctl reload-or-restart aes67-firewall.service") == 1
    assert run.apply({**SETUP, "internet": True})[0] == 0
    with open(FIREWALL) as f:
        assert "udp sport" in f.read()
    assert run.calls().count("systemctl reload-or-restart aes67-firewall.service") == 2
