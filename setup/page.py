"""Draws the frame around each view: the head, the header and, after login, the top bar."""

import json
import os
import socket
from html import escape

import style

GATEWAY_ADDRESS = "10.42.0.1"
PAGE_NAME = "rpi.internal"
REPLUG_NOTE = (
    "The gateway accepts setup only in the first 30 minutes after it starts. Unplug it, plug it"
    " back in, and set it up then."
)
REFRESH = '<meta http-equiv="refresh" content="5">'
HIDDEN = ' class="visually-hidden"'
VIEWS = [("/", "Status"), ("/diagnostics", "Diagnostics"), ("/settings", "Settings")]
LOGOUT = '<form method="post" action="/logout"><button class="secondary">Log out</button></form>'
STORAGE_FAILED = "Storage failed: the gateway keeps its settings only until it restarts."
STORAGE_RESET = (
    " To format the storage, put a file named reset on the SD card's boot partition, then plug the"
    " gateway back in."
)
STORAGE_KEPT = " A reset doesn't format this storage, because it may still hold files."
# The flags whose partition a reset file formats, and those whose partition a later boot may bind.
FORMATTED = (b"unusable", b"unmountable")
MAY_BIND = (b"unbound", b"unchecked")
STORAGE_WAITING = " A reset is waiting: the gateway resets once its storage works again."
RESET_REFUSED = (
    "Storage failed, so the page can't reset the gateway. Put a file named reset on the SD card's"
    " boot partition, then plug the gateway back in. The reset waits until the storage works, or"
    " formats the storage if it's broken."
)

model_line = ""
storage_note = ""
storage_failed = False


def read_model_line(model_path, manifest_path):
    """Reads the model and the version once, when the page starts: they don't change while the
    gateway runs, and each view would otherwise read two files."""
    global model_line
    try:
        with open(model_path, "rb") as f:
            model = f.read().decode(errors="replace").rstrip("\0") or "model unknown"
    except OSError:
        model = "model unknown"
    model_line = f"{model} · {read_version(manifest_path)}"


def read_storage_flag(flag_path, reset_path):
    """The boot leaves the flag when it can't mount the data partition, and nothing removes it
    before the next boot, so the page reads it once. Only a flag that starts with "unusable:" or
    "unmountable:" lets a reset format the partition, so only that note tells the owner how. Only
    an "unbound:" or "unchecked:" flag, a partition that a later boot may bind, says that a reset
    file waits for it: any other flag comes from a partition that the search can't prove or that
    a reset formats. While any flag is set, the page refuses its own reset."""
    global storage_note, storage_failed
    storage_failed = True
    try:
        with open(flag_path, "rb") as f:
            kind = f.read(64).split(b":")[0]
    except FileNotFoundError:
        storage_failed = False
        storage_note = ""
        return
    except OSError:
        kind = b""
    if kind in MAY_BIND and os.path.exists(reset_path):
        advice = STORAGE_WAITING
    else:
        advice = STORAGE_RESET if kind in FORMATTED else STORAGE_KEPT
    storage_note = f'<p class="note">{escape(STORAGE_FAILED + advice)}</p>'


def read_version(manifest_path):
    try:
        with open(manifest_path) as f:
            manifest = json.load(f)
        if manifest["version"] == "local":
            return "local-" + manifest["source_commit"][:12]
        return manifest["version"]
    except (OSError, ValueError, KeyError):
        return "version unknown"


def top_bar(current):
    links = ""
    for path, name in VIEWS:
        here = ' aria-current="page"' if path == current else ""
        links += f'<a href="{path}"{here}>{name}</a>'
    return f'<nav aria-label="Views">{links}{LOGOUT}</nav>'


def render(heading, body, current=None, error=False, refresh=False, hide_heading=False):
    """The whole page. current is the path of a view after login, which adds the top bar. A view
    with refresh reloads itself every 5 seconds; a form never does, so typing is never lost. A
    hidden heading still names the view for screen readers."""
    name = escape(socket.gethostname())
    title = f"{'Error: ' * error}{escape(heading)} · {name}"
    return (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        '<meta name="color-scheme" content="light dark">'
        f"{REFRESH * refresh}"
        f"<title>{title}</title><style>{style.SHEET}</style></head>"
        f'<body><header><h1>{name}</h1><p class="hint">{escape(model_line)}</p>{storage_note}'
        f"{top_bar(current) if current else ''}</header>"
        f"<main><h2{HIDDEN * hide_heading}>{escape(heading)}</h2>{body}</main></body></html>"
    )


def paragraph(text):
    return f"<p>{escape(text)}</p>" if text else ""


def message_page(title, *texts):
    back = '<p><a href="/">Back to the gateway&#x27;s page</a></p>'
    return render(title, "".join(paragraph(text) for text in texts) + back)


def reset_refused_page():
    back = '<p><a href="/">Back to the gateway&#x27;s page</a></p>'
    return render("Can't reset", f'<p class="note">{escape(RESET_REFUSED)}</p>{back}')


def setup_closed_page():
    return render("Setup is closed", paragraph(REPLUG_NOTE))


def unreadable_page():
    return message_page(
        "Can't read the settings",
        "The gateway can't read its saved settings. To start again, put a file named reset on"
        " the SD card's boot partition, then plug the gateway back in.",
    )


def not_found():
    return message_page("Not found", "This page doesn't exist.")
