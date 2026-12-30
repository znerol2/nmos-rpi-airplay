"""The Host header: before setup, any other name leads the phone's captive portal probe to the
page. After setup, the page answers only to its own address."""

import socket

import pytest

from gateway_client import GATEWAY, setup_fields


@pytest.mark.parametrize(
    "host, path",
    [("captive.apple.com", "/hotspot-detect.html"), ("connectivitycheck.gstatic.com", "/gen_204")],
)
def test_before_setup_a_foreign_host_is_sent_to_the_page(gateway, host, path):
    response = gateway.get(path, host=host)
    assert response.status == 302
    assert response.headers["Location"] == f"http://{GATEWAY}/"


def test_after_setup_a_foreign_host_is_not_found(gateway):
    gateway.set_up()
    assert gateway.get("/hotspot-detect.html", host="captive.apple.com").status == 404
    assert gateway.get("/", host="attacker.example").status == 404
    assert gateway.get("/", host=f"{GATEWAY}:80").status == 200


def test_the_page_name_gets_the_page_before_setup(gateway):
    response = gateway.get("/", host="rpi.internal")
    assert response.status == 200
    assert 'name="country"' in response.text


def test_the_page_name_gets_the_page_after_setup(gateway):
    gateway.set_up()
    assert gateway.get("/", host="rpi.internal").status == 200


def test_a_post_from_the_page_name_is_accepted_and_one_from_another_origin_is_not(gateway):
    host = {"Host": "rpi.internal"}
    refused = gateway.post("/setup", setup_fields(), origin="http://evil.example", headers=host)
    assert refused.status == 403
    accepted = gateway.post("/setup", setup_fields(), origin="http://rpi.internal", headers=host)
    assert accepted.status == 200, accepted.text


# Guards code that exists: the host name plus .local was already an own host.
def test_the_host_name_with_local_gets_the_page(gateway):
    assert gateway.get("/", host=f"{socket.gethostname()}.local").status == 200


def test_a_host_name_changed_after_the_start_gets_the_page(gateway, monkeypatch):
    monkeypatch.setattr(socket, "gethostname", lambda: "Renamed-Gateway")
    assert gateway.get("/", host="renamed-gateway").status == 200
    assert gateway.get("/", host="renamed-gateway.local").status == 200


def test_a_host_name_with_markup_is_escaped_in_the_header_and_the_title(gateway, monkeypatch):
    monkeypatch.setattr(socket, "gethostname", lambda: '<b>&"')
    text = gateway.get("/", host='<b>&"').text
    assert "<h1>&lt;b&gt;&amp;&quot;</h1>" in text
    assert "· &lt;b&gt;&amp;&quot;</title>" in text
    assert '<b>&"' not in text
