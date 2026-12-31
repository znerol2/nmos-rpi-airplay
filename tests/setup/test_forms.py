"""The forms: each field's place, attributes and hint, and the view that confirms a reset."""

import re

from gateway_client import setup_fields
from form_markup import SETTINGS_ORDER, SETUP_ORDER, Children, Page, settings_page, text_of


def test_the_setup_form_has_its_fields_in_order_and_hides_the_rest_in_one_closed_group(gateway):
    html = gateway.get().text
    page = Page(html)
    assert page.names() == SETUP_ORDER
    assert page.groups == {"More settings": False}
    country = page.control("country")
    assert country["id"] == "f-country"
    assert country["maxlength"] == "2"
    assert country["autocapitalize"] == "characters"
    assert "required" in country
    assert page.control("page_password")["autocomplete"] == "new-password"
    assert page.control("ap_password")["autocomplete"] == "off"
    assert 'for="f-country"' in html
    assert text_of(html, "h-country").startswith("Two letters, such as GB.")
    assert page.actions == ["/setup"]


def test_the_settings_form_groups_its_fields_and_links_to_the_reset_view(gateway):
    html = settings_page(gateway)
    page = Page(html)
    assert page.names() == SETTINGS_ORDER
    assert page.groups == {
        "Wi-Fi": True, "Ethernet": True, "Names": True, "Media network": False,
        "Maintenance": False,
    }  # fmt: skip
    assert page.actions == ["/logout", "/save"]
    assert '<a href="/reset">' in html
    assert page.control("page_password")["autocomplete"] == "new-password"
    assert "required" not in page.control("page_password")


def test_the_internet_option_is_disabled_with_its_reason_until_a_wifi_password_is_saved(gateway):
    html = settings_page(gateway, ap_password=None)
    page = Page(html)
    assert "disabled" in page.control("internet")
    assert "ap_open" not in page.names()
    assert text_of(html, "h-internet").startswith("Needs a saved Wi-Fi password")


def test_a_saved_wifi_password_enables_the_internet_option_and_shows_open_network(gateway):
    html = settings_page(gateway)
    page = Page(html)
    assert "disabled" not in page.control("internet")
    assert "ap_open" in page.names()
    assert text_of(html, "h-ap_password") == "Empty keeps the current password."
    assert "never the media network" in text_of(html, "h-internet")


def test_the_reset_view_goes_home_before_setup_and_asks_for_a_login_after_it(gateway):
    response = gateway.get("/reset")
    assert response.status == 303
    assert response.headers["Location"] == "/"
    gateway.set_up()
    assert 'name="next" value="/reset"' in gateway.get("/reset").text


def test_the_reset_view_posts_to_reset_and_can_be_cancelled(gateway):
    gateway.set_up()
    response = gateway.get("/reset", cookie=gateway.log_in())
    assert response.status == 200
    assert Page(response.text).actions == ["/logout", "/reset"]
    assert "Reset the gateway</button>" in response.text
    assert '<a class="secondary" href="/settings">Cancel</a>' in response.text


def test_the_address_radios_labels_and_fixed_fields_share_one_fieldset(gateway):
    for html in (gateway.get().text, settings_page(gateway)):
        children = Children(html, "fieldset").children
        shape = [(tag, attrs.get("id") or attrs.get("for") or attrs.get("class"))
                 for tag, attrs in children if tag != "legend"]  # fmt: skip
        assert shape == [
            ("input", "f-address-dhcp"), ("label", "f-address-dhcp"),
            ("input", "f-address-static"), ("label", "f-address-static"), ("div", "fixed"),
        ]  # fmt: skip
        assert [attrs.get("class") for tag, attrs in children if tag == "label"] == ["choice"] * 2
        assert 'id="f-ip"' in html and 'id="f-router"' in html
        assert html.index('<div class="fixed">') < html.index('id="f-ip"')
        assert html.index('id="f-router"') < html.index("</fieldset>")
        assert text_of(html, "h-ip") == "Such as 192.0.2.10."
        assert text_of(html, "h-router") == "Its first three numbers match the address."
        assert "Fallback keeps sending on the gateway&#x27;s internal clock while PTP is lost." in (
            text_of(html, "h-clock_mode")
        )


def test_a_checkbox_comes_before_its_label_and_hint(gateway):
    html = settings_page(gateway, ap_password=None)
    assert re.search(
        r'<input type="checkbox" id="f-internet" name="internet"[^>]* disabled[^>]*>'
        r'<label class="choice" for="f-internet">Internet through Ethernet</label>'
        r'<p class="hint" id="h-internet">',
        html,
    )
    assert re.search(
        r'<input type="checkbox" id="f-airplay_on_ethernet"[^>]*>'
        r'<label class="choice" for="f-airplay_on_ethernet">',
        html,
    )


def test_the_wifi_password_is_masked_until_its_box_is_ticked(gateway):
    box = (
        r'<input type="checkbox" id="show-ap_password">'
        r'<label class="choice" for="show-ap_password">Show the password</label>'
        r'<input type="text" id="f-ap_password" name="ap_password" class="secret"[^>]*>'
    )
    failed = gateway.post("/setup", setup_fields(country="", ap_password="typed-secret-42")).text
    for html in (gateway.get().text, failed, settings_page(gateway)):
        field = re.search(box, html)
        assert field and " value=" not in field[0]
        assert "typed-secret-42" not in html
        password = Page(html).control("ap_password")
        assert (password["autocomplete"], password["spellcheck"]) == ("off", "false")
        assert password["autocapitalize"] == "none"
        assert Page(html).control("page_password")["type"] == "password"
        # The sheet hides the text while the box before the field isn't ticked.
        assert ":not(:checked)+label+.secret{-webkit-text-security:disc}" in html
