"""The forms after a failed post: the marked fields, the groups that open, the typed values that
come back and the error summary."""

import re

from form_markup import Page, text_of
from gateway_client import AP_PASSWORD, PAGE_PASSWORD, setup_fields


def test_a_failed_post_marks_each_field_and_opens_the_group_that_holds_it(gateway):
    gateway.set_up()
    cookie = gateway.log_in()
    fields = setup_fields(country="GBR", ptp_domain="abc", ssid="Lounge", page_password="short")
    response = gateway.post("/save", fields, cookie=cookie)
    html = response.text
    page = Page(html)
    assert response.status == 400
    assert "Check the highlighted fields." in html
    assert page.groups["Media network"] is True
    assert page.groups["Maintenance"] is True
    country = page.control("country")
    assert country["aria-invalid"] == "true"
    assert country["aria-describedby"] == "h-country e-country"
    assert text_of(html, "e-country") == "Wi-Fi country must be two letters, such as GB."
    assert page.control("ptp_domain")["aria-invalid"] == "true"
    assert "aria-invalid" not in page.control("ssid")
    assert page.control("ssid")["value"] == "Lounge"
    assert page.control("country")["value"] == "GBR"
    assert "novalidate" in html
    for secret in (AP_PASSWORD, PAGE_PASSWORD, "short"):
        assert secret not in html


def test_a_failed_setup_post_keeps_the_typed_values_and_not_the_passwords(gateway):
    response = gateway.post("/setup", setup_fields(country="", airplay_name="Studio"))
    page = Page(response.text)
    assert page.control("airplay_name")["value"] == "Studio"
    assert page.control("address")["name"] == "address"
    assert "value" not in page.control("ap_password")
    assert AP_PASSWORD not in response.text


def test_the_error_summary_links_to_each_field_in_form_order(gateway):
    gateway.set_up()
    cookie = gateway.log_in()
    fields = setup_fields(ptp_domain="abc", ip="192.0.2.300", country="GBR")
    html = gateway.post("/save", fields, cookie=cookie).text
    summary = re.search(r'<div class="error-summary" role="alert">(.*?)</div>', html)[1]
    assert summary.startswith(
        '<p class="fail"><span class="mark" aria-hidden="true"></span>'
        "Check the highlighted fields.</p><ul>"
    )
    assert re.findall(r'<a href="#([^"]*)">([^<]*)</a>', summary) == [
        ("f-country", "Wi-Fi country"), ("f-ip", "IPv4 address"), ("f-ptp_domain", "PTP domain"),
    ]  # fmt: skip
    assert html.index('<h2 class="visually-hidden">Settings</h2>') < html.index(
        '<div class="error-summary"'
    )


def test_the_setup_summary_links_the_address_to_its_first_radio(gateway):
    html = gateway.post("/setup", setup_fields(address=None)).text
    assert '<a href="#f-address-dhcp">Ethernet address</a>' in html
    assert "<h2>Set up the gateway</h2>" in html


def test_a_busy_gateway_has_a_summary_without_links(gateway):
    gateway.set_up()
    cookie = gateway.log_in()
    gateway.set_apply_state("activating")
    html = gateway.post("/save", setup_fields(airplay_name="Lounge"), cookie=cookie).text
    summary = re.search(r'<div class="error-summary" role="alert">(.*?)</div>', html)[1]
    assert summary == (
        '<p class="fail"><span class="mark" aria-hidden="true"></span>'
        "The gateway is still applying the last change. Save again in a minute.</p>"
    )
