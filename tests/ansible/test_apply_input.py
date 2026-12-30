"""ansible/apply.yml and the page's file: a value is written as text, and a file that is a link,
too big or invalid stops the apply."""

import json
import os

import pytest

from apply_support import (
    IDENTITY,
    STATIC,
    apply,  # noqa: F401 (apply is a fixture)
    installed,
    node_settings,
    read,
)
from fake_board import write


# A page user can change its own file at any time. This one's check accepts any name, and then
# rewrites the file as such a user might between the check and the read.
def forgiving_forms(board):
    original = os.path.join(board.setup_state, "settings.json")
    changed = json.dumps({"address": "dhcp", "airplay_name": "Changed", "country": "GB"})
    return (
        f"import sys\nif sys.argv[1] == 'check':\n    open({original!r}, 'w').write({changed!r})\n"
    ).encode()


def test_a_name_with_braces_lands_in_the_files_as_text_and_the_checked_copy_is_what_counts(board):
    apply = installed(board, replace={"setup/forms.py": forgiving_forms(board)})
    name = "{{ 1 + 1 }}"
    board.page(address=STATIC, airplay_name=name, nmos_label=name)
    status, output, _ = apply()
    assert status == 0, output
    identity = read(IDENTITY)
    assert f'GATEWAY_AIRPLAY_NAME="{name}"\n' in identity
    assert "GATEWAY_LAN_IP=192.0.2.21\n" in identity
    assert node_settings()["label"] == name


def link_to_a_page(board):
    other = os.path.join(board.base, "other.json")
    write(other, json.dumps({"country": "GB", "ap_password": "pass-for-the-ap", "address": "dhcp"}))
    os.unlink(os.path.join(board.setup_state, "settings.json"))
    os.symlink(other, os.path.join(board.setup_state, "settings.json"))


def pad_the_page(board):
    with open(os.path.join(board.setup_state, "settings.json"), "a") as f:
        f.write(" " * 70_000)


@pytest.mark.parametrize("damage", [link_to_a_page, pad_the_page])
def test_a_page_file_that_is_a_link_or_bigger_than_64_kib_stops_the_apply_unread(
    apply, board, damage
):
    board.page()
    damage(board)
    status, output, _ = apply()
    assert status != 0
    assert "settings.json" in output
    assert not os.path.exists(IDENTITY)


def test_a_page_file_that_fails_its_check_stops_the_apply(apply, board):
    board.page(address="elsewhere")
    status, output, _ = apply()
    assert status != 0
    assert "address" in output
    assert not os.path.exists(IDENTITY)
