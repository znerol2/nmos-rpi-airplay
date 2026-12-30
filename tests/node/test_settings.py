"""The node's own settings, checked at start."""

import pytest


@pytest.mark.parametrize(
    "name, value",
    [
        ("aes67_receiver_ptimes_us", "1000,250"),
        ("aes67_sender_ptime_us", 500),
        ("aes67_poll_ms", 0),
    ],
)
def test_a_setting_the_node_cannot_use_stops_it(launch, name, value):
    gateway = launch(settings={name: value}, ready=False)
    assert gateway.exit_code(seconds=10) == 1, "the node kept running"
    with open(gateway.log_path) as f:
        errors = [line for line in f if f"{name} is " in line and str(value) in line]
    assert errors, "no error line names the setting and its value"
