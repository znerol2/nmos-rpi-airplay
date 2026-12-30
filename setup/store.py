"""Keeps the setup page's two files in its state folder: settings.json and the page password.

The gateway counts as set up once the password file exists, so setup writes it last. Each write
goes to a temporary file in the same folder first, so a power cut leaves the old file or the new
one, never half of one. Both files are readable by the page's own user only.
"""

import json
import os
import tempfile

SETTINGS = "settings.json"
PASSWORD = "password"


def write_temporary(folder, text):
    """A new file in folder that holds text, on disk, with mode 0600. Returns its path."""
    fd, path = tempfile.mkstemp(dir=folder, prefix=".new-")
    with os.fdopen(fd, "w") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    return path


def sync_folder(folder):
    """Makes a rename or a removal in folder survive a power cut."""
    fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
    os.fsync(fd)
    os.close(fd)


def replace(folder, name, text):
    os.replace(write_temporary(folder, text), os.path.join(folder, name))
    sync_folder(folder)


def write_settings(folder, settings):
    replace(folder, SETTINGS, json.dumps(settings, indent=2) + "\n")


def create_password(folder, password_hash):
    """Like O_EXCL, link fails when the file exists, so only the first setup wins. Unlike it, the
    file appears with its whole content."""
    path = write_temporary(folder, password_hash)
    try:
        os.link(path, os.path.join(folder, PASSWORD))
    finally:
        os.unlink(path)
    sync_folder(folder)


def is_set_up(folder):
    return os.path.exists(os.path.join(folder, PASSWORD))


class Unreadable(Exception):
    """A saved file is missing, can't be read or doesn't parse."""


def read(folder, name, parse):
    try:
        with open(os.path.join(folder, name)) as f:
            return parse(f.read())
    except (OSError, ValueError) as error:
        raise Unreadable(name) from error


def read_settings(folder):
    return read(folder, SETTINGS, json.loads)


def read_password_hash(folder):
    return read(folder, PASSWORD, password_line)


def password_line(text):
    """The salt and the hash in hex, or ValueError, so a broken file reads as unreadable."""
    salt, digest = text.split()
    bytes.fromhex(salt + digest)
    return text


def reset(folder):
    """The password goes first: from then on, the gateway counts as not set up."""
    os.unlink(os.path.join(folder, PASSWORD))
    os.unlink(os.path.join(folder, SETTINGS))
    sync_folder(folder)
