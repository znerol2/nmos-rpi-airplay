"""The frame around every view: the header with the gateway's name, model and version."""

import socket

import pytest

from gateway_client import MANIFEST, setup_fields


def model_line(gateway):
    """The header's second line, found by its class."""
    text = gateway.get().text
    return text.split('<p class="hint">')[1].split("</p>")[0]


def test_the_header_shows_the_model_and_the_version(gateway):
    assert model_line(gateway) == "Raspberry Pi 3 Model B Rev 1.2 · 1.4.0"


def test_a_local_build_shows_its_commit(start_gateway):
    gateway = start_gateway(manifest=MANIFEST.replace("1.4.0", "local"))
    assert model_line(gateway) == "Raspberry Pi 3 Model B Rev 1.2 · local-" + "ab" * 6


@pytest.mark.parametrize(
    "files, expected",
    [
        ({"model": None}, "model unknown · 1.4.0"),
        ({"manifest": None}, "Raspberry Pi 3 Model B Rev 1.2 · version unknown"),
        ({"manifest": "{"}, "Raspberry Pi 3 Model B Rev 1.2 · version unknown"),
    ],
)
def test_a_missing_or_unreadable_file_gets_a_fallback(start_gateway, files, expected):
    assert model_line(start_gateway(**files)) == expected


def test_files_changed_after_the_start_change_nothing(gateway):
    with open(gateway.model, "wb") as f:
        f.write(b"Another board\0")
    with open(gateway.manifest, "w") as f:
        f.write('{"version": "9.9.9"}')
    assert model_line(gateway) == "Raspberry Pi 3 Model B Rev 1.2 · 1.4.0"


def test_the_title_has_the_heading_and_the_gateway_name(gateway):
    name = socket.gethostname()
    assert f"<title>Set up the gateway · {name}</title>" in gateway.get().text
    assert f"<h1>{name}</h1>" in gateway.get().text


def test_a_failed_post_marks_the_title(gateway):
    response = gateway.post("/setup", {"country": "GB"})
    assert response.status == 400
    assert f"<title>Error: Set up the gateway · {socket.gethostname()}</title>" in response.text


def test_after_the_claim_window_the_setup_is_closed(gateway):
    gateway.set_uptime(2000)
    response = gateway.get()
    assert "<title>Setup is closed · " in response.text
    assert "set it up then." in response.text


def test_the_top_bar_shows_after_login_only(gateway):
    gateway.set_up()
    assert "<nav" not in gateway.get().text
    page = gateway.get("/settings", cookie=gateway.log_in()).text
    assert '<a href="/settings" aria-current="page">Settings</a>' in page
    assert '<form method="post" action="/logout">' in page


def test_a_message_links_back_to_the_page(gateway):
    response = gateway.get("/nowhere")
    assert response.status == 404
    assert '<a href="/">Back to the gateway&#x27;s page</a>' in response.text


def test_a_data_partition_that_failed_shows_on_every_view_and_setup_still_works(start_gateway):
    gateway = start_gateway(storage_failed="unusable: e2fsck can't repair /dev/mmcblk0p3 safely\n")
    note = '<p class="note">Storage failed: the gateway keeps its settings only until it restarts.'
    assert note in gateway.get().text.split("</header>")[0]
    assert "put a file named reset" in gateway.get().text
    assert gateway.post("/setup", setup_fields()).status == 200
    assert gateway.files() == ["password", "settings.json"]
    assert note in gateway.get("/login").text


def test_a_data_partition_that_didnt_mount_shows_the_reset_advice(start_gateway):
    header = start_gateway(storage_failed="unmountable: can't mount /x\n").get().text
    assert "To format the storage, put a file named reset" in header.split("</header>")[0]


KEPT = [
    "unbound: can't bind /var/lib/aes67-setup\n",
    "unchecked: e2fsck didn't check /x: exit 8\n",
    "no partition\n",
]


@pytest.mark.parametrize("reason", KEPT)
def test_a_data_partition_that_a_reset_wont_format_shows_a_note_without_the_reset(
    start_gateway, reason
):
    header = start_gateway(storage_failed=reason).get().text.split("</header>")[0]
    assert '<p class="note">Storage failed: the gateway keeps its settings only until' in header
    assert "A reset doesn&#x27;t format this storage" in header
    assert "reset on the SD card" not in header


@pytest.mark.parametrize("reason", KEPT[:2])
def test_a_reset_that_waits_for_the_storage_says_so_and_gives_no_reset_advice(
    start_gateway, reason
):
    gateway = start_gateway(storage_failed=reason, reset_waiting=True)
    header = gateway.get().text.split("</header>")[0]
    assert "A reset is waiting: the gateway resets once its storage works again." in header
    assert "put a file named reset" not in header


@pytest.mark.parametrize(
    "reason, note",
    [
        ("no partition\n", "A reset doesn&#x27;t format this storage"),
        ("unusable: e2fsck can't repair /x safely\n", "put a file named reset"),
    ],
)
def test_a_reset_file_says_it_waits_only_for_a_partition_that_may_bind_again(
    start_gateway, reason, note
):
    gateway = start_gateway(storage_failed=reason, reset_waiting=True)
    header = gateway.get().text.split("</header>")[0]
    assert note in header
    assert "A reset is waiting" not in header


@pytest.mark.parametrize("reset_waiting", [False, True])
def test_two_cards_with_one_id_ask_the_owner_to_remove_one(start_gateway, reset_waiting):
    gateway = start_gateway(storage_failed="twins: 2 cards\n", reset_waiting=reset_waiting)
    header = gateway.get().text.split("</header>")[0]
    assert '<p class="note">Two cards with the same ID are attached, so the gateway' in header
    assert "remove one card, then plug it back in." in header
    assert "Storage failed" not in header and "named reset" not in header


def test_a_data_partition_that_mounted_shows_no_note(gateway):
    assert '<p class="note">Storage failed' not in gateway.get().text
