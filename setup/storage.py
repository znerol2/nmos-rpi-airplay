"""Says why the data partition isn't in use, from the flag that the boot or the apply leaves, and
whether a reset helps. Each request reads the flag, because an apply may set it later."""

import os

FAILED = "Storage failed: the gateway keeps its settings only until it restarts."
RESET = (
    " To format the storage, put a file named reset on the SD card's boot partition, then plug the"
    " gateway back in."
)
KEPT = " A reset doesn't format this storage, because it may still hold files."
WAITING = " A reset is waiting: the gateway resets once its storage works again."
REFUSED = (
    "Storage failed, so the page can't reset the gateway. Put a file named reset on the SD card's"
    " boot partition, then plug the gateway back in. The reset waits until the storage works, or"
    " formats the storage if it's broken."
)
FORGETS = "The gateway may forget its settings and the page password when it reboots."
TWINS = "Two cards with the same ID are attached, so "
REMOVE_ONE = " Unplug the gateway, remove one card, then plug it back in."
TWINS_NOTE = TWINS + "the gateway may not keep its settings and doesn't reset." + REMOVE_ONE
TWINS_REFUSED = TWINS + "the page can't reset the gateway." + REMOVE_ONE
# The flags whose partition a reset file formats, and those whose partition a later boot may bind.
FORMATTED = (b"unusable", b"unmountable")
MAY_BIND = (b"unbound", b"unchecked")

flag_path = ""
reset_path = ""


def flag_kind():
    """The flag's first word, or None without a flag. A flag that can't be read counts as one."""
    try:
        with open(flag_path, "rb") as f:
            return f.read(64).split(b":")[0]
    except FileNotFoundError:
        return None
    except OSError:
        return b""


def note():
    """What the header says while the flag is set, or "". Only a partition that a reset formats
    gets the advice to reset, and only one that a later boot may bind says that a reset waits."""
    kind = flag_kind()
    if kind is None:
        return ""
    if kind == b"twins":
        return TWINS_NOTE
    if kind in MAY_BIND and os.path.exists(reset_path):
        return FAILED + WAITING
    return FAILED + (RESET if kind in FORMATTED else KEPT)


def reset_refusal():
    """Why the page refuses its own reset while the flag is set, or ""."""
    kind = flag_kind()
    if kind is None:
        return ""
    return TWINS_REFUSED if kind == b"twins" else REFUSED


def reboot_warning():
    """What a reboot may lose while the flag is set, or ""."""
    return "" if flag_kind() is None else FORGETS
