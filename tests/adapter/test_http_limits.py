"""The adapter's HTTP server refuses a bad or large Content-Length, a Transfer-Encoding, a GET
with a body and a client that stalls."""

import socket
import time

import pytest


def raw_request(adapter, length_header, body=b""):
    request = f"PATCH /api/v1/route HTTP/1.1\r\nHost: x\r\nContent-Length: {length_header}\r\n\r\n"
    with socket.create_connection(("127.0.0.1", adapter.port), timeout=15) as s:
        s.sendall(request.encode("latin-1") + body)
        return s.recv(4096).decode()


# Past 4300 digits, int() refuses the text; a superscript digit passes isdigit() alone.
TOO_LONG = "1" * 5000


@pytest.mark.parametrize(
    "length",
    ["abc", "-5", "1.5", TOO_LONG, "\u00b2"],
    ids=["letters", "negative", "fraction", "too long for int", "superscript digit"],
)
def test_an_invalid_content_length_gets_400(adapter, length):
    assert raw_request(adapter, length).startswith("HTTP/1.1 400")


def test_a_content_length_over_the_limit_gets_413(adapter):
    assert raw_request(adapter, str(10**9)).startswith("HTTP/1.1 413")


def answers_to(adapter, first):
    """All the server sends back for the first request with a status request after it."""
    second = "GET /api/v1/status HTTP/1.1\r\nHost: x\r\n\r\n"
    with socket.create_connection(("127.0.0.1", adapter.port), timeout=15) as s:
        s.sendall((first + second).encode("latin-1"))
        answers = b""
        while chunk := s.recv(4096):
            answers += chunk
    return answers


@pytest.mark.parametrize(
    "first",
    [
        "PATCH /api/v1/route HTTP/1.1\r\nHost: x\r\nContent-Length: abc\r\n\r\n",
        f"PATCH /api/v1/route HTTP/1.1\r\nHost: x\r\nContent-Length: {10**9}\r\n\r\n",
        f"PATCH /api/v1/route HTTP/1.1\r\nHost: x\r\nContent-Length: {TOO_LONG}\r\n\r\n",
        "PATCH /api/v1/route HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\n\r\n"
        "2\r\n{}\r\n0\r\n\r\n",
        "GET /api/v1/status HTTP/1.1\r\nHost: x\r\nTransfer-Encoding: chunked\r\n\r\n0\r\n\r\n",
        "GET /api/v1/status HTTP/1.1\r\nHost: x\r\nContent-Length: 2\r\n\r\n{}",
        "GET /api/v1/status HTTP/1.1\r\nHost: x\r\nContent-Length: abc\r\n\r\n",
    ],
    ids=[
        "PATCH bad length",
        "PATCH over the limit",
        "PATCH length too long for int",
        "PATCH chunked",
        "GET chunked",
        "GET with a body",
        "GET bad length",
    ],
)
def test_a_framing_error_closes_the_connection(adapter, first):
    answers = answers_to(adapter, first)
    assert answers.count(b"HTTP/1.") == 1
    assert b"Connection: close" in answers


@pytest.mark.parametrize("header", ["Transfer-Encoding: chunked", "Content-Length: 2"])
def test_a_get_with_a_body_gets_400(adapter, header):
    first = f"GET /api/v1/status HTTP/1.1\r\nHost: x\r\n{header}\r\n\r\n"
    assert answers_to(adapter, first).startswith(b"HTTP/1.1 400")


def test_a_get_with_an_empty_body_is_answered(adapter):
    first = "GET /api/v1/status HTTP/1.1\r\nHost: x\r\nContent-Length: 0\r\n\r\n"
    assert answers_to(adapter, first).count(b"HTTP/1.1 200") == 2


def test_a_client_that_stops_sending_is_dropped_after_a_timeout(adapter):
    with socket.create_connection(("127.0.0.1", adapter.port), timeout=20) as s:
        s.sendall(b"PATCH /api/v1/route HTTP/1.1\r\nHost: x\r\nContent-Length: 100\r\n\r\n{")
        start = time.time()
        while s.recv(4096):
            pass
        assert time.time() - start < 15
