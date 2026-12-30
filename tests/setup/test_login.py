"""The settings after setup: a login for every view and change, same-origin posts only, one apply
at a time, and a reset."""

import json
import threading
import time

import pytest

import auth
import store
from gateway_client import AP_PASSWORD, GATEWAY, PAGE_PASSWORD, setup_fields


def test_the_settings_need_a_login(gateway):
    gateway.set_up()
    page = gateway.get("/settings").text
    assert 'name="password"' in page
    assert 'name="country"' not in page
    response = gateway.post("/save", setup_fields(page_password=None))
    assert response.status == 403
    assert gateway.calls() == ["--no-block start aes67-apply.service"]


def test_a_wrong_password_is_refused_after_a_delay(gateway):
    gateway.set_up()
    start = time.monotonic()
    response = gateway.post("/login", {"password": "wrong-password"})
    assert response.status == 403
    assert time.monotonic() - start >= 1


def test_the_right_password_logs_in_while_a_guess_holds_the_lock(gateway):
    gateway.set_up()
    guess = threading.Thread(target=gateway.post, args=("/login", {"password": "wrong-one"}))
    guess.start()
    time.sleep(0.3)
    response = gateway.post("/login", {"password": "page-secret-42"})
    guess.join()
    assert response.status == 303
    assert "session=" in response.headers["Set-Cookie"]


def test_a_login_gives_up_waiting_for_the_lock_after_a_bound(gateway, monkeypatch):
    gateway.set_up()
    monkeypatch.setattr(auth, "LOGIN_LOCK_WAIT_S", 0.2)
    with auth.LOGIN_LOCK:
        start = time.monotonic()
        response = gateway.post("/login", {"password": "page-secret-42"})
    assert response.status == 403
    assert 0.2 <= time.monotonic() - start < 1


def test_a_foreign_cookie_doesnt_break_the_page(gateway):
    gateway.set_up()
    response = gateway.get("/settings", cookie=f"a@b=1; {gateway.log_in()}")
    assert response.status == 200
    assert 'name="country"' in response.text


def test_a_new_page_password_ends_every_session(gateway):
    gateway.set_up()
    old_cookie = gateway.log_in()
    fields = setup_fields(ap_password="", page_password="new-page-secret")
    assert gateway.post("/save", fields, cookie=gateway.log_in()).status == 200
    assert gateway.post("/login", {"password": "page-secret-42"}).status == 403
    new_cookie = gateway.log_in("new-page-secret")
    assert 'name="country"' in gateway.get("/settings", cookie=new_cookie).text
    assert 'name="country"' not in gateway.get("/settings", cookie=old_cookie).text


def test_the_session_cookie_is_for_this_page_only(gateway):
    gateway.set_up()
    response = gateway.post("/login", {"password": "page-secret-42"})
    flags = [flag.strip() for flag in response.headers["Set-Cookie"].split(";")[1:]]
    assert "HttpOnly" in flags
    assert "SameSite=Strict" in flags


@pytest.mark.parametrize(
    "headers",
    [
        {"Origin": "http://attacker.example"},
        {"Origin": "null"},
        {"Referer": "http://attacker.example/"},
        {},
    ],
    ids=["other-origin", "null-origin", "other-referer", "neither"],
)
def test_a_cross_origin_post_is_refused(gateway, headers):
    gateway.set_up()
    cookie = gateway.log_in()
    fields = setup_fields(page_password=None, airplay_name="Hijacked")
    response = gateway.post("/save", fields, cookie=cookie, origin=None, headers=headers)
    assert response.status == 403
    assert "Hijacked" not in gateway.read("settings.json")


def test_a_same_origin_referer_is_enough_without_origin(gateway):
    gateway.set_up()
    response = gateway.post(
        "/login",
        {"password": "page-secret-42"},
        origin=None,
        headers={"Referer": f"http://{GATEWAY}/"},
    )
    assert response.status == 303


def test_a_second_setup_is_refused(gateway):
    gateway.set_up()
    before = gateway.read("password"), gateway.read("settings.json")
    response = gateway.post("/setup", setup_fields(page_password="someone-else"))
    assert response.status == 409
    assert (gateway.read("password"), gateway.read("settings.json")) == before
    assert len(gateway.calls()) == 1


@pytest.mark.parametrize("state", ["activating", "deactivating"])
def test_a_save_waits_for_the_running_apply(gateway, state):
    gateway.set_up()
    cookie = gateway.log_in()
    gateway.set_apply_state(state)
    fields = setup_fields(page_password=None, ap_password="", airplay_name="Lounge")
    response = gateway.post("/save", fields, cookie=cookie)
    assert response.status == 409
    assert "Save again in a minute" in response.text
    assert len(gateway.calls()) == 1
    gateway.set_apply_state("inactive")
    assert gateway.post("/save", fields, cookie=cookie).status == 200
    saved = json.loads(gateway.read("settings.json"))
    assert saved["airplay_name"] == "Lounge"
    assert saved["ap_password"] == AP_PASSWORD
    assert gateway.calls() == ["--no-block start aes67-apply.service"] * 2


def test_reset_removes_both_files_and_starts_the_apply(gateway):
    gateway.set_up()
    cookie = gateway.log_in()
    assert gateway.post("/reset", {}, cookie=cookie).status == 200
    assert gateway.files() == []
    assert gateway.calls() == ["--no-block start aes67-apply.service"] * 2
    assert 'name="page_password"' in gateway.get("/").text
    gateway.set_up()
    assert 'name="country"' not in gateway.get("/settings", cookie=cookie).text


def test_reset_says_to_replug_the_gateway(gateway):
    gateway.set_up()
    gateway.set_uptime(60 * 60)
    response = gateway.post("/reset", {}, cookie=gateway.log_in())
    assert "unplug it" in response.text
    assert "Unplug" in gateway.get("/").text


def test_the_settings_page_never_shows_the_stored_wifi_password(gateway):
    gateway.set_up()
    page = gateway.get("/settings", cookie=gateway.log_in()).text
    assert "Studio speakers" in page
    assert AP_PASSWORD not in page


def test_the_settings_page_shows_a_failed_apply(gateway):
    gateway.set_up()
    cookie = gateway.log_in()
    gateway.set_apply_state("failed")
    assert "failed" in gateway.get("/settings", cookie=cookie).text


def test_a_login_that_overlaps_a_password_change_gets_no_session(gateway, monkeypatch):
    gateway.set_up()
    checked = auth.may_log_in

    def change_during_the_check(password, stored):
        # The owner saves a new page password while this login's check runs.
        result = checked(password, stored)
        store.replace(gateway.folder, store.PASSWORD, auth.hash_password("new-page-secret"))
        return result

    monkeypatch.setattr(auth, "may_log_in", change_during_the_check)
    response = gateway.post("/login", {"password": PAGE_PASSWORD})
    assert response.status == 403
    assert "Set-Cookie" not in response.headers
