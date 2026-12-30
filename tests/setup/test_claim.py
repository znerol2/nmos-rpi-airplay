"""The claim window: a gateway that nobody set up accepts setup only in the first 30 minutes after
it starts, so a stranger in range can't take it over later."""

from gateway_client import setup_fields


def test_after_30_minutes_setup_is_refused_with_the_replug_message(gateway):
    gateway.set_uptime(30 * 60 + 1)
    assert "Unplug" in gateway.get("/").text
    response = gateway.post("/setup", setup_fields())
    assert response.status == 403
    assert "Unplug" in response.text
    assert gateway.files() == []
    assert gateway.calls() == []
