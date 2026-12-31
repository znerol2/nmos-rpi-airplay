"""The page's reset while the data partition failed at boot: the page's folder is then in RAM, so
the reset would last only until the storage works again, and the page refuses it."""

import pytest

FLAGS = ["unbound: can't bind /x\n", "unusable: e2fsck can't repair /x safely\n", "no partition\n"]


@pytest.mark.parametrize("flag", FLAGS)
def test_a_reset_while_storage_failed_is_refused_and_changes_nothing(start_gateway, flag):
    gateway = start_gateway(storage_failed=flag)
    gateway.set_up()
    cookie = gateway.log_in()
    response = gateway.post("/reset", {}, cookie=cookie)
    assert response.status == 409
    main = response.text.split("<main>")[1]
    assert '<p class="note">Storage failed, so the page can&#x27;t reset the gateway.' in main
    assert "Put a file named reset on the SD card" in main
    assert gateway.files() == ["password", "settings.json"]
    assert gateway.calls() == ["--no-block start aes67-apply.service"]
    assert gateway.get("/settings", cookie=cookie).status == 200


def test_a_reset_asks_the_owner_to_remove_a_second_card_that_appeared_late(gateway, tmp_path):
    gateway.set_up()
    (tmp_path / "aes67-data-failed").write_text("twins: 2 cards\n")
    response = gateway.post("/reset", {}, cookie=gateway.log_in())
    assert response.status == 409
    main = response.text.split("<main>")[1]
    assert '<p class="note">Two cards with the same ID are attached, so the page can' in main
    assert "named reset" not in main
    assert gateway.files() == ["password", "settings.json"]
