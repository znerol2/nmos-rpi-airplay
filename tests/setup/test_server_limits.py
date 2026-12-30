"""Connection limits: a large body is refused before it is read, and a client that sends nothing
holds only its own connection."""

import socket
import time

import server


def test_a_body_over_16_kib_is_refused_before_it_arrives(gateway):
    head = (
        "POST /setup HTTP/1.1\r\nHost: 10.42.0.1\r\nOrigin: http://10.42.0.1\r\n"
        f"Content-Length: {16 * 1024 + 1}\r\n\r\n"
    )
    with socket.create_connection(("127.0.0.1", gateway.port), timeout=5) as client:
        client.sendall(head.encode())
        assert client.recv(1024).startswith(b"HTTP/1.0 413 ")
    assert gateway.files() == []


def test_an_idle_connection_does_not_block_a_second_client(gateway):
    with socket.create_connection(("127.0.0.1", gateway.port)):
        start = time.monotonic()
        assert gateway.get("/").status == 200
        assert time.monotonic() - start < 2


def test_an_idle_connection_is_closed_after_the_timeout(gateway, monkeypatch):
    monkeypatch.setattr(server.SetupHandler, "timeout", 0.5)
    with socket.create_connection(("127.0.0.1", gateway.port), timeout=5) as idle:
        assert idle.recv(1024) == b""
