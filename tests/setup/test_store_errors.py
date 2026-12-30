"""A missing or broken settings file stops the page from showing the settings, never from
serving."""

import os

import pytest


@pytest.mark.parametrize("content", ["{not json", None], ids=["corrupt", "missing"])
def test_broken_settings_say_how_to_start_again(gateway, content):
    gateway.set_up()
    cookie = gateway.log_in()
    path = os.path.join(gateway.folder, "settings.json")
    if content is None:
        os.unlink(path)
    else:
        with open(path, "w") as f:
            f.write(content)
    for _ in range(2):
        response = gateway.get("/settings", cookie=cookie)
        assert response.status == 500
        assert "read its saved settings" in response.text
        assert "file named reset" in response.text


def test_a_second_reset_with_the_old_cookie_goes_home(gateway):
    gateway.set_up()
    cookie = gateway.log_in()
    assert gateway.post("/reset", {}, cookie=cookie).status == 200
    response = gateway.post("/reset", {}, cookie=cookie)
    assert response.status == 303
    assert response.headers["Location"] == "/"


def test_a_broken_password_file_says_how_to_start_again(gateway):
    gateway.set_up()
    with open(os.path.join(gateway.folder, "password"), "w") as f:
        f.write("not a hash")
    response = gateway.post("/login", {"password": "page-secret-42"})
    assert response.status == 500
    assert "file named reset" in response.text
