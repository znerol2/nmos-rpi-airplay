"""scripts/aes67-twin-cards.sh, which tells whether one attached card alone has the root's ID. The
partitions are a fake sysfs with the lines that a board's kernel lists. It runs with only the
initramfs's commands, from busybox or from the host."""

import os

import pytest

from conftest import run, toolset
from helpers import REPO, list_partitions

SCRIPT = os.path.join(REPO, "scripts", "aes67-twin-cards.sh")
ROOT = "console=tty1 root=PARTUUID=1234abcd-02 rootfstype=ext4 rootwait\n"
CARD = {"1": "1234abcd-01", "2": "1234abcd-02", "3": "1234abcd-03"}


def card(disk, ids=CARD):
    return {disk + number: partuuid for number, partuuid in ids.items()}


SD, USB = card("mmcblk0p"), card("sda")
USB_TWIN = {"1": "5678abcd-01", "2": "5678abcd-02"}
GPT = {"1": "12345678-0000-4000-8000-000000000000"}


@pytest.fixture(params=["busybox", "host"])
def check(tmp_path, request):
    """Runs the script on the partitions, and gives its exit status and the flag's text."""
    shell = toolset(tmp_path / "tools", request.param)
    flag = tmp_path / "flag"

    def check(partitions, cmdline=ROOT, older_flag=None):
        list_partitions(tmp_path / "block", partitions)
        (tmp_path / "cmdline").write_text(cmdline)
        if older_flag:
            flag.write_text(older_flag)
        env = dict(
            os.environ,
            PATH=str(tmp_path / "tools"),
            AES67_CMDLINE=str(tmp_path / "cmdline"),
            AES67_BLOCK=str(tmp_path / "block"),
        )
        result = run(*shell, SCRIPT, str(flag), env=env)
        return result.returncode, flag.read_text() if flag.exists() else None

    return check


@pytest.mark.parametrize(
    "others",
    [{}, card("sda", GPT), {**card("sda", USB_TWIN), **card("sdb", USB_TWIN)}],
    ids=["one card", "a GPT disk", "two other disks that share an ID"],
)
def test_a_card_with_its_own_id_passes(check, others):
    assert check({**SD, **others, "sdc": None}) == (0, None)


# The kernel lists a USB reader before or after the card slot.
@pytest.mark.parametrize(
    "cards",
    [{**SD, **USB}, {**card("aaa"), **SD}, {**SD, **card("sda", {"1": CARD["1"]})}],
    ids=["reader last", "reader first", "a second card with only a boot partition"],
)
def test_two_cards_with_the_roots_id_leave_the_flag(check, cards):
    status, flag = check(cards)
    assert status == 1
    assert flag.startswith("twins: ")


@pytest.mark.parametrize(
    "partitions, cmdline",
    [(USB_TWIN, ROOT), (SD, "root=/dev/mmcblk0p2\n"), (SD, "")],
    ids=["the root's card is gone", "a root by its device name", "no root"],
)
def test_a_root_it_cant_find_by_its_id_leaves_the_flag(check, partitions, cmdline):
    status, flag = check(partitions, cmdline)
    assert status == 1
    assert flag.startswith("unproven: ")


def test_the_ids_match_in_any_case(check):
    upper = ROOT.replace("1234abcd", "1234ABCD")
    assert check(SD, upper) == (0, None)
    assert check({**SD, **USB}, upper)[1].startswith("twins: ")


def test_an_entry_it_cant_read_leaves_the_flag(check, tmp_path):
    os.makedirs(tmp_path / "block" / "sda" / "uevent")
    status, flag = check(SD)
    assert status == 1
    assert flag.startswith("unproven: ")


def test_two_cards_replace_an_older_flag_and_one_card_keeps_it(check):
    older = "unusable: e2fsck can't repair /dev/mmcblk0p3 safely\n"
    assert check(SD, older_flag=older) == (0, older)
    assert check({**SD, **USB})[1].startswith("twins: ")
