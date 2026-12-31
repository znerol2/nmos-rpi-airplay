"""The reboot from the settings page: its view, who may post it, and what it leaves alone."""

import pytest

from form_markup import Page
from gateway_client import setup_fields

START = "--no-block start aes67-reboot.service"
FORGETS = "The gateway may forget its settings and the page password when it reboots."


@pytest.fixture
def ready_gateway(gateway):
    gateway.set_up()
    gateway.cookie = gateway.log_in()
    return gateway


def reboots(gateway):
    return [call for call in gateway.calls() if "aes67-reboot" in call]


def test_the_settings_link_to_a_view_that_asks_first(ready_gateway):
    gateway = ready_gateway
    settings = gateway.get("/settings", gateway.cookie).text
    assert '<a href="/reboot">Reboot the gateway…</a>' in settings
    page = gateway.get("/reboot", gateway.cookie)
    assert page.status == 200
    assert Page(page.text).actions == ["/logout", "/reboot"]
    assert "off for about a minute, and the audio stops" in page.text
    assert '<a class="secondary" href="/settings">Cancel</a>' in page.text
    assert FORGETS not in page.text
    assert reboots(gateway) == []


def test_the_view_warns_when_the_settings_may_be_lost(ready_gateway, tmp_path):
    (tmp_path / "aes67-data-failed").write_text("unusable: e2fsck can't repair /x safely\n")
    assert FORGETS in ready_gateway.get("/reboot", ready_gateway.cookie).text


def test_a_reboot_starts_its_unit_once_and_changes_nothing_else(ready_gateway):
    gateway = ready_gateway
    before = [gateway.read(name) for name in gateway.files()]
    response = gateway.post("/reboot", {}, cookie=gateway.cookie)
    assert response.status == 200
    assert "Join the Wi-Fi network" in response.text
    assert reboots(gateway) == [START]
    assert [gateway.read(name) for name in gateway.files()] == before
    assert gateway.get("/settings", gateway.cookie).text.count('name="country"') == 1


def test_a_reboot_needs_a_login_that_returns_to_it(gateway):
    assert gateway.get("/reboot").headers["Location"] == "/"
    gateway.set_up()
    assert 'name="next" value="/reboot"' in gateway.get("/reboot").text
    response = gateway.post("/reboot", {})
    assert response.status == 403
    assert 'name="next" value="/reboot"' in response.text
    login = gateway.post("/login", {"password": "page-secret-42", "next": "/reboot"})
    assert login.headers["Location"] == "/reboot"
    assert reboots(gateway) == []


def test_another_site_cant_reboot_the_gateway(ready_gateway):
    gateway = ready_gateway
    for origin in ("http://attacker.example", None):
        assert gateway.post("/reboot", {}, cookie=gateway.cookie, origin=origin).status == 403
    assert reboots(gateway) == []


def test_a_reboot_waits_for_a_running_apply(ready_gateway):
    gateway = ready_gateway
    gateway.set_apply_state("activating")
    response = gateway.post("/reboot", {}, cookie=gateway.cookie)
    assert response.status == 409
    assert "applying the last change" in response.text
    assert reboots(gateway) == []


def test_no_change_begins_between_an_accepted_reboot_and_the_shutdown(clock, ready_gateway):
    # The clock comes first, so that the setup's own start counts on it too.
    gateway = ready_gateway
    # The apply unit last changed long before the reboot starts.
    gateway.set_apply_state("inactive", changed_us=1)
    clock.advance(2)
    assert gateway.post("/reboot", {}, cookie=gateway.cookie).status == 200
    files = gateway.files()
    assert gateway.post("/reset", {}, cookie=gateway.cookie).status == 409
    assert gateway.post("/save", setup_fields(), cookie=gateway.cookie).status == 409
    assert gateway.files() == files
    # The board is still up, so the reboot failed, and changes work again.
    clock.advance(2)
    assert gateway.post("/reset", {}, cookie=gateway.cookie).status == 200


def test_a_refused_reboot_says_to_unplug_and_shows_the_error(ready_gateway):
    gateway = ready_gateway
    gateway.refuse_starts("Access <denied>.")
    response = gateway.post("/reboot", {}, cookie=gateway.cookie)
    assert response.status == 500
    assert "Unplug the gateway and plug it back in." in response.text
    assert "Details: Access &lt;denied&gt;." in response.text
