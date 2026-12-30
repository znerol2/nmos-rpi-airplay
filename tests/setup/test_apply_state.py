"""The apply unit's state as the page sees it: one systemctl call in 5 seconds, and a start that
counts as running until the unit takes it up."""

import pytest

import apply_state
from gateway_client import AP_PASSWORD, PAGE_PASSWORD, setup_fields


def show_calls(gateway):
    return len(gateway.all_calls()) - len(gateway.calls())


@pytest.mark.parametrize(
    "unit_state, expected",
    [
        ("activating", "applying"),
        ("deactivating", "applying"),
        ("failed", "failed"),
        ("inactive", "idle"),
        ("active", "idle"),
    ],
)
def test_the_unit_state_gives_the_apply_state(gateway, unit_state, expected):
    gateway.set_apply_state(unit_state)
    assert apply_state.state() == expected


def test_an_unreadable_answer_counts_as_applying(gateway):
    gateway.set_apply_state("inactive", changed_us="n/a")
    assert apply_state.state() == "applying"


def test_a_start_counts_as_applying_until_the_unit_takes_it_up(gateway, clock):
    gateway.set_apply_state("inactive", changed_us=0)
    assert apply_state.start() is None
    clock.seconds += 59
    assert apply_state.state() == "applying"
    clock.seconds += 1
    assert apply_state.state(ask_now=True) == "idle"


def test_a_start_ends_once_the_unit_changes_state(gateway, clock):
    gateway.set_apply_state("inactive", changed_us=0)
    apply_state.start()
    assert apply_state.state() == "applying"
    gateway.set_apply_state("inactive", changed_us=int(clock.seconds * 10**6) + 1)
    assert apply_state.state(ask_now=True) == "idle"


def test_the_state_is_kept_for_five_seconds_but_asked_again_after_a_start(gateway, clock):
    assert apply_state.state() == "idle"
    gateway.set_apply_state("failed")
    clock.seconds += 4
    assert apply_state.state() == "idle"
    assert show_calls(gateway) == 1
    clock.seconds += 1
    assert apply_state.state() == "failed"
    apply_state.start()
    apply_state.state()
    assert show_calls(gateway) == 3


def test_a_save_while_applying_keeps_the_typed_values(gateway):
    gateway.set_up()
    cookie = gateway.log_in()
    gateway.set_apply_state("activating")
    fields = setup_fields(page_password=PAGE_PASSWORD, airplay_name="Lounge")
    response = gateway.post("/save", fields, cookie=cookie)
    assert response.status == 409
    assert "The gateway is still applying the last change." in response.text
    assert 'value="Lounge"' in response.text
    assert PAGE_PASSWORD not in response.text
    assert AP_PASSWORD not in response.text


def test_a_reset_while_applying_is_refused(gateway):
    gateway.set_up()
    cookie = gateway.log_in()
    gateway.set_apply_state("deactivating")
    response = gateway.post("/reset", {}, cookie=cookie)
    assert response.status == 409
    assert "<title>Busy · " in response.text
    assert gateway.files() == ["password", "settings.json"]
