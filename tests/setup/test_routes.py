"""Where each route sends a browser before setup, before login and after it."""

import pytest

from gateway_client import setup_fields

LOGIN_ENDED = "Your login has ended. Log in again."


def next_field(path):
    return f'name="next" value="{path}"'


def test_before_setup_the_settings_and_the_login_go_home(gateway):
    for path in ("/settings", "/login"):
        response = gateway.get(path)
        assert response.status == 303
        assert response.headers["Location"] == "/"


def test_logged_out_views_ask_for_a_login_that_returns_to_them(gateway):
    gateway.set_up()
    settings = gateway.get("/settings")
    assert settings.status == 200
    assert next_field("/settings") in settings.text
    assert 'name="country"' not in settings.text
    assert next_field("/") in gateway.get("/login").text


@pytest.mark.parametrize("path, next_path", [("/save", "/settings"), ("/reset", "/reset")])
def test_a_change_without_a_session_asks_for_a_new_login(gateway, path, next_path):
    gateway.set_up()
    response = gateway.post(path, setup_fields(page_password=None))
    assert response.status == 403
    assert LOGIN_ENDED in response.text
    assert next_field(next_path) in response.text
    assert gateway.files() == ["password", "settings.json"]


def test_a_login_returns_to_the_page_it_was_asked_for(gateway):
    gateway.set_up()
    fields = {"password": "page-secret-42", "next": "/settings"}
    assert gateway.post("/login", fields).headers["Location"] == "/settings"


@pytest.mark.parametrize("target", ["http://attacker.example/", "//attacker.example", "/settings/"])
def test_a_login_never_sends_the_browser_elsewhere(gateway, target):
    gateway.set_up()
    response = gateway.post("/login", {"password": "page-secret-42", "next": target})
    assert response.status == 303
    assert response.headers["Location"] == "/"


def test_logged_in_the_login_goes_home(gateway):
    gateway.set_up()
    response = gateway.get("/login", cookie=gateway.log_in())
    assert response.status == 303
    assert response.headers["Location"] == "/"
