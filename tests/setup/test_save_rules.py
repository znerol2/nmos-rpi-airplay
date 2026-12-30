"""What a save does with the apply's state: it waits for a running apply, and a save that changes
nothing or only the page password starts no apply."""

from gateway_client import AP_PASSWORD, PAGE_PASSWORD, setup_fields

APPLY = "--no-block start aes67-apply.service"
NEW_PAGE_PASSWORD = "new-page-secret"


def logged_in(gateway):
    gateway.set_up()
    return gateway.log_in()


def test_a_save_while_applying_answers_409_with_the_typed_values(gateway):
    cookie = logged_in(gateway)
    gateway.set_apply_state("activating")
    response = gateway.post("/save", setup_fields(airplay_name="Lounge"), cookie=cookie)
    assert response.status == 409
    assert (
        '<div class="error-summary" role="alert"><p class="fail"><span class="mark"'
        ' aria-hidden="true"></span>The gateway is still applying the last change.'
        " Save again in a minute.</p></div>"
    ) in response.text
    assert 'value="Lounge"' in response.text
    assert PAGE_PASSWORD not in response.text
    assert AP_PASSWORD not in response.text
    settings = gateway.get("/settings", cookie=cookie).text
    assert "The gateway is applying the last change. You can save again once it ends." in settings


def test_the_settings_view_shows_a_failed_apply(gateway):
    cookie = logged_in(gateway)
    gateway.set_apply_state("failed")
    text = gateway.get("/settings", cookie=cookie).text
    assert "The last change failed to apply. Check the values and save again." in text


def test_a_save_without_a_change_starts_nothing(gateway):
    cookie = logged_in(gateway)
    before = gateway.read("settings.json")
    response = gateway.post("/save", setup_fields(page_password=None), cookie=cookie)
    assert response.status == 200
    assert "<title>No change · " in response.text
    assert "These are the settings the gateway already has, so it keeps running." in response.text
    assert gateway.read("settings.json") == before
    assert gateway.calls() == [APPLY]


def test_a_save_without_a_change_starts_the_apply_after_a_failed_one(gateway):
    cookie = logged_in(gateway)
    gateway.set_apply_state("failed")
    response = gateway.post("/save", setup_fields(page_password=None), cookie=cookie)
    assert response.status == 200
    assert "<title>Saved · " in response.text
    assert gateway.calls() == [APPLY, APPLY]


def test_a_new_page_password_alone_ends_all_sessions_and_starts_nothing(gateway):
    cookie = logged_in(gateway)
    other = gateway.log_in()
    old_hash = gateway.read("password")
    fields = setup_fields(page_password=NEW_PAGE_PASSWORD)
    response = gateway.post("/save", fields, cookie=cookie)
    assert response.status == 200
    assert "The page password is changed. Log in again with the new one." in response.text
    assert gateway.read("password") != old_hash
    assert gateway.calls() == [APPLY]
    for old_cookie in (cookie, other):
        assert 'name="country"' not in gateway.get("/settings", cookie=old_cookie).text
    gateway.log_in(NEW_PAGE_PASSWORD)


def test_a_save_after_a_refused_start_applies_again(gateway):
    gateway.set_up()
    cookie = gateway.log_in()
    fields = setup_fields(ap_password="", page_password="", airplay_name="Hall")
    gateway.refuse_starts()
    assert gateway.post("/save", fields, cookie=cookie).status == 500
    gateway.refuse_starts(False)
    starts = len([call for call in gateway.calls() if "start" in call])
    response = gateway.post("/save", fields, cookie=cookie)
    assert response.status == 200
    assert "keeps running" not in response.text
    assert len([call for call in gateway.calls() if "start" in call]) == starts + 1
