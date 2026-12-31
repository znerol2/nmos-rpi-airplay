"""The live refresh: a cookie remembers it, so it lasts from view to view."""

import pytest

from status_helpers import gateway, view  # noqa: F401

REFRESH = '<meta http-equiv="refresh" content="5">'
FLAGS = "HttpOnly; SameSite=Strict; Path=/"


@pytest.mark.parametrize("path", ["/", "/diagnostics"])
def test_live_and_stop_store_the_choice_and_return_to_the_plain_view(gateway, path):
    for query, cookie in (("live=1", "live=1"), ("live=0", "live=; Max-Age=0")):
        for method in ("GET", "HEAD"):
            response = gateway.request(method, f"{path}?{query}")
            assert response.status == 303
            assert response.headers["Location"] == path
            assert response.headers["Set-Cookie"] == f"{cookie}; {FLAGS}"


def test_both_views_refresh_while_the_cookie_is_set_and_no_form_does(gateway):
    live = f"{gateway.cookie}; live=1"
    for path in ("/", "/diagnostics"):
        assert REFRESH in gateway.get(path, live).text
        assert REFRESH not in gateway.get(path, gateway.cookie).text
        assert REFRESH not in gateway.get(path, f"{gateway.cookie}; live=2").text
    for path in ("/settings", "/reset", "/reboot"):
        assert REFRESH not in gateway.get(path, live).text
    assert REFRESH not in gateway.get("/diagnostics", "live=1").text


def test_the_setup_form_never_refreshes(gateway):
    gateway.post("/reset", {}, cookie=gateway.cookie)
    page = gateway.get("/", "live=1").text
    assert 'name="country"' in page
    assert REFRESH not in page


def test_a_view_offers_live_or_stop(gateway):
    gateway.write_status(age=4)
    assert (
        '<p class="hint meta">Updated 4 s ago. <a href="/">Refresh</a>'
        ' <a href="/?live=1">Live</a></p>'
    ) in view(gateway)
    for path in ("/", "/diagnostics"):
        live = gateway.get(path, f"{gateway.cookie}; live=1").text
        assert f'Updated 4 s ago. <a href="{path}?live=0">Stop</a></p>' in live
        assert ">Live<" not in live and ">Refresh<" not in live
