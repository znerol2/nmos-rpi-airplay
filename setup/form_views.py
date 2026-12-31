"""Builds the views that hold a form: setup, settings, reset and login."""

import socket
from html import escape

from fields import Form
from form_input import LABELS, SAVE_LABELS
from form_parts import (
    NEW_PASSWORD,
    WIFI_PASSWORD,
    airplay_on_ethernet,
    country,
    error_summary,
    ethernet_address,
    form,
    group,
    media_network,
    names,
    ssh_key,
)
from page import note, paragraph, render

PLAIN_HTTP_NOTE = "Plain HTTP: anyone in range can read what you type here, passwords included."
OPEN_NETWORK_NOTE = (
    "Leave it empty to keep the network open. Then anyone in range can join it and play audio,"
    " and the page password travels unencrypted at each login. Otherwise use 8 to 63 characters."
)
KEEP_PASSWORD = "Empty keeps the current password."
OPEN_NETWORK_HINT = "Removes the Wi-Fi password. Anyone in range can then join it and play audio."
INTERNET_NEEDS_PASSWORD = (
    "Needs a saved Wi-Fi password: on an open network, anyone in range could use the venue's"
    " internet connection."
)
INTERNET_HINT = (
    "Wi-Fi clients reach the internet through the venue's network, never the media network."
)
RESTART_NOTE = "Saving restarts the gateway, so the audio stops for a moment."
LOGIN_PROMPT = "Log in to see this page."
WRONG_PASSWORD = "Wrong password, or another login was running. Try again in a moment."
LOGIN_ENDED = "Your login has ended. Log in again."
APPLY_STATES = {
    "applying": "The gateway is applying the last change. You can save again once it ends.",
    "failed": "The last change failed to apply. Check the values and save again.",
}
CANCEL = '<a class="secondary" href="/settings">Cancel</a>'
STILL_APPLYING = "The gateway is still applying the last change. Save again in a minute."


def setup_fields(f):
    page_password = f.text(
        "page_password",
        "At least 8 characters. You need it to change settings later.",
        required=True,
        **NEW_PASSWORD,
    )
    wifi_password = f.secret(
        "ap_password",
        OPEN_NETWORK_NOTE,
        "Wi-Fi password (optional)",
        warning=True,
        **WIFI_PASSWORD,
    )
    more = names(f, socket.gethostname()) + media_network(f) + airplay_on_ethernet(f) + ssh_key(f)
    return (
        country(f)
        + ethernet_address(f)
        + page_password
        + wifi_password
        + group("More settings", more, is_open=False)
        + paragraph(RESTART_NOTE)
    )


def setup_page(values, errors=None, summary=""):
    """The setup form. errors holds each bad field's error text by the field's name."""
    errors = errors or {}
    f = Form(values, errors, LABELS)
    fields = setup_fields(f)
    failed = bool(errors or summary)
    body = (
        error_summary(f, summary)
        + f'<p class="note">{escape(PLAIN_HTTP_NOTE)}</p>'
        + form("/setup", fields, "Save", failed)
    )
    return render("Set up the gateway", body, error=failed)


def wifi_fields(f, has_wifi_password):
    """The Wi-Fi password and its options. The page has no scripts, so the internet option is
    disabled, not hidden, while the gateway has no password to protect the network with."""
    if has_wifi_password:
        password = f.secret("ap_password", KEEP_PASSWORD, **WIFI_PASSWORD)
        password += f.checkbox("ap_open", OPEN_NETWORK_HINT, "Open network")
        internet_hint = INTERNET_HINT
    else:
        password = f.secret("ap_password", OPEN_NETWORK_NOTE, warning=True, **WIFI_PASSWORD)
        internet_hint = INTERNET_NEEDS_PASSWORD
    internet = f.checkbox("internet", internet_hint, disabled=not has_wifi_password)
    return country(f) + password + internet


def settings_fields(f, has_wifi_password):
    gateway_name = socket.gethostname()
    address_note = (
        f"The page's address http://{gateway_name}.local/ always uses the gateway's name."
    )
    page_password = f.text(
        "page_password", "Empty keeps the current one. At least 8 characters.", **NEW_PASSWORD
    )
    maintenance = (
        ssh_key(f)
        + page_password
        + '<p><a href="/reboot">Reboot the gateway…</a></p>'
        + '<p><a href="/reset">Reset the gateway…</a></p>'
    )
    return (
        group("Wi-Fi", wifi_fields(f, has_wifi_password))
        + group("Ethernet", ethernet_address(f) + airplay_on_ethernet(f))
        + group("Names", names(f, gateway_name) + paragraph(address_note))
        + group("Media network", media_network(f), is_open=False)
        + group("Maintenance", maintenance, is_open=False)
        + paragraph(RESTART_NOTE)
    )


def settings_page(values, apply_state, has_wifi_password, errors=None, summary=""):
    """The settings form. errors holds each bad field's error text by the field's name."""
    errors = errors or {}
    f = Form(values, errors, SAVE_LABELS)
    fields = settings_fields(f, has_wifi_password)
    failed = bool(errors or summary)
    body = (
        paragraph(APPLY_STATES.get(apply_state, ""))
        + error_summary(f, summary)
        + form("/save", fields, "Save", failed)
    )
    return render("Settings", body, "/settings", error=failed, hide_heading=True)


def reboot_page(warning):
    text = (
        "The gateway is off for about a minute, and the audio stops. Your phone may have to join"
        " the Wi-Fi network again."
    )
    body = paragraph(text) + note(warning) + form("/reboot", "", "Reboot the gateway") + CANCEL
    return render("Reboot the gateway", body, "/reboot")


def reset_page():
    text = (
        "Reset removes every setting and the page password. The gateway then restarts on the open"
        f" Wi-Fi network {socket.gethostname()}, and needs setting up again."
    )
    body = paragraph(text) + form("/reset", "", "Reset the gateway", style="danger") + CANCEL
    return render("Reset the gateway", body, "/reset")


def login_page(next_path, text=LOGIN_PROMPT):
    f = Form({}, {}, {})
    fields = (
        f.text(
            "password",
            label="Page password",
            type="password",
            autocomplete="current-password",
            required=True,
        )
        + f'<input type="hidden" name="next" value="{escape(next_path)}">'
    )
    return render("Log in", paragraph(text) + form("/login", fields, "Log in"))


def form_values(settings):
    """The form's field values for stored settings. The Wi-Fi password never goes back out."""
    values = {key: str(value) for key, value in settings.items() if type(value) in (str, int)}
    values.pop("ap_password", None)
    if settings["address"] != "dhcp":
        values.update(settings["address"])
        values["address"] = "static"
    for key in ("internet", "airplay_on_ethernet"):
        if settings.get(key) is True:
            values[key] = "on"
    return values
