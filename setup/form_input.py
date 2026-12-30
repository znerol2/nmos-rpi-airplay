"""Turns the fields of a posted form into settings, with one error text for each bad field.

Every value goes through the check that forms.py runs on the saved file. Posted fields that
aren't settings are ignored here; the file check refuses them.
"""

import re

import forms

MISSING = "is missing."
LABELS = {
    "country": "Wi-Fi country",
    "address": "Ethernet address",
    "ip": "IPv4 address",
    "router": "Router",
    "ap_password": "Wi-Fi password",
    "ssid": "Network name",
    "airplay_name": "AirPlay name",
    "nmos_label": "NMOS label",
    "registry_url": "NMOS registry URL",
    "ptp_domain": "PTP domain",
    "ptime_us": "Packet time",
    "clock_mode": "Clock mode",
    "ssh_key": "SSH public key",
    "internet": "Internet through Ethernet",
    "page_password": "Page password",
}
# The settings form names the two password fields for what they replace.
SAVE_LABELS = {**LABELS, "ap_password": "New Wi-Fi password", "page_password": "New page password"}
OPTIONAL_TEXT = ("ssid", "airplay_name", "nmos_label", "registry_url", "clock_mode", "ssh_key")


def setup_settings(fields):
    """The settings of a setup post, and the error texts by field name."""
    errors = {}
    settings = common_settings(fields, errors)
    take(settings, errors, "ap_password", fields.get("ap_password", ""))
    # Setup has no internet option: the network starts isolated.
    settings["internet"] = False
    check_page_password(fields.get("page_password", ""), errors, required=True)
    return settings, error_texts(errors, LABELS)


def saved_settings(fields, stored):
    """The settings of a save post over the stored ones, and the error texts by field name."""
    errors = {}
    settings = common_settings(fields, errors)
    settle_wifi_password(fields, stored, settings, errors)
    settings["internet"] = internet(fields, settings, errors)
    check_page_password(fields.get("page_password", ""), errors, required=False)
    return settings, error_texts(errors, SAVE_LABELS)


def common_settings(fields, errors):
    settings = {}
    if fields.get("country"):
        take(settings, errors, "country", fields["country"].upper())
    else:
        errors["country"] = MISSING
    address = read_address(fields, errors)
    if address:
        settings["address"] = address
    for key in OPTIONAL_TEXT:
        take(settings, errors, key, fields.get(key, ""))
    for key in ("ptp_domain", "ptime_us"):
        take(settings, errors, key, number(fields.get(key, "")))
    # A ticked checkbox sends its name, and an empty one sends nothing.
    settings["airplay_on_ethernet"] = "airplay_on_ethernet" in fields
    return settings


def take(settings, errors, key, value):
    """Keeps a value that passes its check, or notes its error. An empty value stays out."""
    if value == "":
        return
    try:
        forms.CHECKS[key](value)
    except forms.Invalid as error:
        errors[key] = str(error)
    else:
        settings[key] = value


def number(text):
    """Only a few ASCII digits make a number: int() would also read the digits of other scripts,
    and refuses thousands of digits. Other text stays text, which the field's check refuses with
    its own error."""
    return int(text) if re.fullmatch("[0-9]{1,9}", text) else text


def read_address(fields, errors):
    """The address setting, or None with the errors at the radios or the two boxes."""
    if fields.get("address") == "dhcp":
        return "dhcp"
    if fields.get("address") != "static":
        errors["address"] = MISSING
        return None
    ip = read_ipv4(fields, "ip", errors)
    router = read_ipv4(fields, "router", errors)
    if ip is None or router is None:
        return None
    try:
        forms.check_router(router, ip)
    except forms.Invalid as error:
        errors["router"] = str(error)
        return None
    return {"ip": str(ip), "router": str(router)}


def read_ipv4(fields, key, errors):
    if not fields.get(key):
        errors[key] = MISSING
        return None
    try:
        return forms.ipv4(fields[key], key)
    except forms.Invalid as error:
        errors[key] = str(error)
        return None


def settle_wifi_password(fields, stored, settings, errors):
    """Open network removes the Wi-Fi password, a typed one replaces it, and otherwise the
    saved one stays."""
    typed = fields.get("ap_password", "")
    if "ap_open" not in fields:
        # The saved password goes through the check too, so a bad one is named at its field.
        take(settings, errors, "ap_password", typed or stored.get("ap_password", ""))
    elif typed:
        errors["ap_password"] = "must be empty when Open network is ticked."


def internet(fields, settings, errors):
    """Whether Wi-Fi clients get the internet. Open network turns it off, and otherwise it needs
    the Wi-Fi password that the save settled on."""
    if "ap_open" in fields or "internet" not in fields:
        return False
    # A typed password with its own error says enough.
    if "ap_password" not in settings and "ap_password" not in errors:
        errors["internet"] = forms.NEEDS_WIFI_PASSWORD
    return True


def check_page_password(password, errors, required):
    if required and not password:
        errors["page_password"] = MISSING
    elif password and len(password) < 8:
        errors["page_password"] = "must be at least 8 characters long."


def error_texts(errors, labels):
    return {field: f"{labels[field]} {phrase}" for field, phrase in errors.items()}
