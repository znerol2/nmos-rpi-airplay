"""Every response carries the page's security headers, the standard library's own errors too,
and only the page's own paths answer."""

import pytest

from gateway_client import GATEWAY

PAGE_HEADERS = {
    "Content-Type": "text/html; charset=utf-8",
    "Cache-Control": "no-store",
    "Content-Security-Policy": (
        "default-src 'none'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'"
    ),
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "same-origin",
}


def assert_page_headers(headers):
    for name, value in PAGE_HEADERS.items():
        assert headers[name] == value, name


def test_pages_and_redirects_carry_the_headers(gateway):
    for response, status in [
        (gateway.get("/"), 200),
        (gateway.post("/login", {"password": "x"}), 303),
        (gateway.post("/setup", {}, origin="http://evil.example"), 403),
        (gateway.get("/missing"), 404),
    ]:
        assert response.status == status
        assert_page_headers(response.headers)


@pytest.mark.parametrize(
    "request_head, status",
    [
        (
            f"POST /setup HTTP/1.0\r\nHost: {GATEWAY}\r\nOrigin: http://{GATEWAY}\r\n"
            f"Content-Length: {16 * 1024 + 1}\r\n\r\n",
            413,
        ),
        (f"PUT / HTTP/1.0\r\nHost: {GATEWAY}\r\n\r\n", 501),
        ("GET / extra HTTP/1.0\r\n\r\n", 400),
    ],
    ids=["long post", "unknown method", "bad request line"],
)
def test_refusals_and_the_standard_librarys_errors_carry_the_headers(gateway, request_head, status):
    status_line, headers = gateway.send_raw(request_head)
    assert status_line.startswith(f"HTTP/1.0 {status} ")
    assert_page_headers(headers)


def test_a_query_string_is_not_found(gateway):
    assert gateway.get("/?x=1").status == 404


def test_head_answers_like_get_without_a_body(gateway):
    get = gateway.get("/")
    head = gateway.request("HEAD", "/")
    assert head.status == get.status
    assert head.headers["Content-Length"] == get.headers["Content-Length"]
    assert_page_headers(head.headers)
    assert head.text == ""


def test_the_live_views_answer_and_head_matches_get(gateway):
    gateway.set_up()
    cookie = gateway.log_in()
    assert gateway.get("/?live=1").status == 200
    assert gateway.get("/diagnostics?live=1", cookie=cookie).status == 200
    get = gateway.get("/?live=1")
    head = gateway.request("HEAD", "/?live=1")
    assert head.status == 200
    assert head.headers["Content-Length"] == get.headers["Content-Length"]
    assert_page_headers(head.headers)
    assert head.text == ""


@pytest.mark.parametrize(
    "path",
    ["/?", "/?live=2", "/?live=", "/?live=1&live=1", "/?live=1&x=1", "/settings?live=1",
     "/login?live=1", "/diagnostics?live=0"],
)  # fmt: skip
def test_any_other_query_is_not_found(gateway, path):
    gateway.set_up()
    assert gateway.get(path, cookie=gateway.log_in()).status == 404


def test_logged_out_the_live_diagnostics_ask_for_a_login_to_the_plain_view(gateway):
    gateway.set_up()
    page = gateway.get("/diagnostics?live=1").text
    assert 'name="next" value="/diagnostics"' in page
