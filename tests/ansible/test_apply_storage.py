"""ansible/apply.yml on a board whose data partition didn't mount at boot: it formats the
partition that the initramfs found, and boots again, only when a reset file asks for it, only when
the flag says the filesystem is unusable or unmountable, and never while the partition is
mounted or a second card has the same ID. A format that fails leaves the flag and the reset file,
and the rest of the apply still gives the board its access point."""

import os
import subprocess

import pytest

from apply_support import KEYFILE, apply  # noqa: F401 (apply is a fixture)
from fake_board import restarts, write

BROKEN = b"not a filesystem" * 4096


def broken_partition(board):
    with open(board.data_device, "wb") as f:
        f.write(BROKEN)
    write(board.data_flag, "unusable: e2fsck can't repair the data partition safely\n")


def label(device):
    result = subprocess.run(["e2label", device], capture_output=True, text=True)
    return result.stdout.strip() if result.returncode == 0 else None


def reboots():
    return [line for line in restarts() if line.endswith("reboot")]


def test_a_reset_file_formats_only_a_broken_partition_and_boots_again(apply, board):
    reset = os.path.join(board.boot, "reset")
    write(board.data_device, "the mounted partition\n")
    write(reset, "")
    assert apply()[0] == 0
    assert label(board.data_device) is None
    # Without a reset file, the board keeps the broken partition, and its settings live in RAM.
    broken_partition(board)
    board.page()
    status, output, _ = apply()
    assert status == 0, output
    with open(board.data_device, "rb") as f:
        assert f.read() == BROKEN
    assert reboots() == []
    write(reset, "")
    status, output, _ = apply()
    assert status == 0, output
    assert label(board.data_device) == "aes67-data"
    assert not os.path.exists(reset)
    assert reboots() == ["--no-block reboot"]


def healthy_partition(board):
    command = ["mkfs.ext4", "-q", "-F", "-L", "aes67-data", board.data_device, "1M"]
    subprocess.run(command, check=True)
    with open(board.data_device, "rb") as f:
        return f.read()


def test_a_reset_file_formats_a_partition_that_passed_its_check_but_didnt_mount(apply, board):
    healthy = healthy_partition(board)
    write(board.data_flag, "unmountable: can't mount the data partition\n")
    reset = os.path.join(board.boot, "reset")
    write(reset, "")
    status, output, _ = apply()
    assert status == 0, output
    with open(board.data_device, "rb") as f:
        assert f.read() != healthy
    assert label(board.data_device) == "aes67-data"
    assert not os.path.exists(reset)
    assert reboots() == ["--no-block reboot"]


# A step after a good mount, or an e2fsck that couldn't check the partition, says nothing of damage.
@pytest.mark.parametrize(
    "flag", ["unbound: can't bind /var/lib/aes67-setup\n", "unchecked: e2fsck didn't check /x\n"]
)
def test_a_partition_with_no_proof_of_damage_is_never_formatted(apply, board, flag):
    healthy = healthy_partition(board)
    write(board.data_flag, flag)
    write(os.path.join(board.boot, "reset"), "")
    status, output, _ = apply()
    assert status == 0, output
    with open(board.data_device, "rb") as f:
        assert f.read() == healthy
    assert os.path.exists(board.data_flag)
    assert reboots() == []


def no_device_file(board):
    os.unlink(board.data_device_file)


def mounted(board):
    write(board.mounts, f"{board.data_device} /var/lib/aes67-data ext4 rw 0 0\n")


def unformattable(board):
    write(board.data_device_file, os.path.join(board.base, "no-such-folder", "data.img") + "\n")


@pytest.mark.parametrize("fault", [no_device_file, mounted, unformattable])
def test_a_format_that_cant_run_changes_nothing_and_the_access_point_still_comes_up(
    apply, board, fault
):
    broken_partition(board)
    reset = os.path.join(board.boot, "reset")
    write(reset, "")
    fault(board)
    status, output, _ = apply()
    assert status == 0, output
    with open(board.data_device, "rb") as f:
        assert f.read() == BROKEN
    assert os.path.exists(board.data_flag)
    # The reset waits for a boot whose format works, and nothing reboots in a loop.
    assert os.path.exists(reset)
    assert reboots() == []
    assert os.path.exists(KEYFILE)


def second_card(board):
    board.attach_card("sda")


def no_check(board):
    os.unlink("/opt/aes67-gateway/current/scripts/aes67-twin-cards.sh")


# The reset file may be on the other card. An older flag that allows a format doesn't count.
@pytest.mark.parametrize("unusable", [False, True])
@pytest.mark.parametrize("fault", [second_card, no_check])
def test_a_reset_file_does_nothing_unless_one_card_alone_has_the_roots_id(
    apply, board, fault, unusable
):
    if unusable:
        broken_partition(board)
    else:
        healthy_partition(board)
    with open(board.data_device, "rb") as f:
        before = f.read()
    board.page()
    reset = os.path.join(board.boot, "reset")
    write(reset, "")
    fault(board)
    status, output, _ = apply()
    assert status == 0, output
    with open(board.data_device, "rb") as f:
        assert f.read() == before
    assert sorted(os.listdir(board.setup_state)) == ["password", "settings.json"]
    assert os.path.exists(reset)
    assert reboots() == []
    assert os.path.exists(KEYFILE)
