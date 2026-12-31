"""Carries out the posts that change the gateway. Each function takes the server and the posted
fields, and returns the reply as (status, html) or (status, html, headers)."""

import socket

import apply_state
import auth
import form_input
import form_views
import page
import storage
import store

BUSY = page.message_page("Busy", "The gateway is applying the last change. Try again in a minute.")
NOT_APPLIED = (
    "The settings are saved, but the gateway couldn't start applying them. Unplug the gateway and"
    " plug it back in to apply them."
)
SAVED = "The gateway restarts with the new settings, so the audio stops for a moment."
NO_CHANGE = "These are the settings the gateway already has, so it keeps running."
REBOOT_UNIT = "aes67-reboot.service"
REBOOTING = (
    "The gateway reboots, which takes about a minute. Join the Wi-Fi network again if your phone"
    " left it, then open this page."
)
REPLUG = "Unplug the gateway and plug it back in."
PASSWORD_CHANGED = "The page password is changed. Log in again with the new one."


def is_applying():
    """A change asks systemd now: a start while the last change still runs would be lost."""
    return apply_state.state(ask_now=True) == "applying"


def start_apply(text, title="Saved"):
    error = apply_state.start()
    if error is not None:
        return 500, page.message_page("Saved, but not applied", NOT_APPLIED, f"Details: {error}")
    return 200, page.message_page(title, text)


def set_up_message(settings, gateway_name):
    """Tells the user how to rejoin the network, and where the page is now."""
    network = settings.get("ssid") or gateway_name
    if settings.get("ap_password"):
        rejoin = f"Join the Wi-Fi network {network} again with its new password."
    else:
        rejoin = f"If your phone leaves the Wi-Fi network {network}, join it again."
    addresses = (
        f"http://{page.PAGE_NAME}/, http://{gateway_name}.local/ or"
        f" http://{page.GATEWAY_ADDRESS}/"
    )
    return f"The gateway restarts with these settings. {rejoin} Then open this page at {addresses}."


def set_up(server, fields):
    if store.is_set_up(server.folder):
        text = "This gateway is set up. Log in to change its settings."
        return 409, page.message_page("Already set up", text)
    if not auth.in_claim_window(server.uptime_path):
        return 403, page.message_page("Setup is closed", page.REPLUG_NOTE)
    if is_applying():
        return 409, form_views.setup_page(fields, summary=form_views.STILL_APPLYING)
    settings, errors = form_input.setup_settings(fields)
    if errors:
        return 400, form_views.setup_page(fields, errors)
    store.write_settings(server.folder, settings)
    store.create_password(server.folder, auth.hash_password(fields["page_password"]))
    return start_apply(set_up_message(settings, socket.gethostname()))


def save(server, fields):
    stored = store.read_settings(server.folder)
    has_wifi_password = "ap_password" in stored
    state = apply_state.state(ask_now=True)
    if state == "applying":
        summary = form_views.STILL_APPLYING
        return 409, form_views.settings_page(fields, state, has_wifi_password, summary=summary)
    settings, errors = form_input.saved_settings(fields, stored)
    if errors:
        return 400, form_views.settings_page(fields, state, has_wifi_password, errors)
    page_password = fields.get("page_password", "")
    # After a failed or refused apply the same settings apply again: the gateway may not run them.
    if settings == stored and state != "failed" and not apply_state.start_refused:
        return unchanged(server, page_password)
    store.write_settings(server.folder, settings)
    if page_password:
        replace_page_password(server, page_password)
    return start_apply(saved_message(stored, settings, bool(page_password)))


def unchanged(server, page_password):
    """A save that changes nothing the apply uses starts no apply, so the audio plays on."""
    if not page_password:
        return 200, page.message_page("No change", NO_CHANGE)
    replace_page_password(server, page_password)
    return 200, page.message_page("Saved", PASSWORD_CHANGED)


def replace_page_password(server, password):
    store.replace(server.folder, store.PASSWORD, auth.hash_password(password))
    # The first page password crossed the open network, so everyone who used it logs in again.
    server.sessions.end_all()


def saved_message(stored, settings, page_password_changed):
    """Tells the user what to do again after a save: rejoin the network, log in again."""
    gateway_name = socket.gethostname()
    network = settings.get("ssid") or gateway_name
    password = settings.get("ap_password")
    password_changed = password != stored.get("ap_password")
    text = SAVED
    if password and password_changed:
        text += f" Join the Wi-Fi network {network} again with its new password."
    elif password_changed or network != (stored.get("ssid") or gateway_name):
        text += f" Join the Wi-Fi network {network} again."
    if page_password_changed:
        text += " Log in again with the new page password."
    return text


def reset(server, fields):
    """While the data partition failed, the page's folder is in RAM, and a reset would delete only
    that copy: the old settings and password would come back once the storage works again. With two
    cards of one ID, the settings may belong to the other card."""
    refusal = storage.reset_refusal()
    if refusal:
        return 409, page.reset_refused_page(refusal)
    if is_applying():
        return 409, BUSY
    server.sessions.end_all()
    store.reset(server.folder)
    text = (
        f"The gateway restarts without settings, on the open Wi-Fi network {socket.gethostname()}."
        " To set it up again, unplug it, plug it back in, and set it up within 30 minutes."
    )
    return start_apply(text, "Reset")


def reboot(server, fields):
    if is_applying():
        return 409, BUSY
    error = apply_state.start(REBOOT_UNIT)
    if error is not None:
        return 500, page.message_page("Can't reboot", REPLUG, f"Details: {error}")
    return 200, page.message_page("Rebooting", REBOOTING)
