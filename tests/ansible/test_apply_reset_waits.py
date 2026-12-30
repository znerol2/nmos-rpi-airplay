"""ansible/apply.yml with a reset file while the data partition is unbound, unchecked or not found:
the folders on the partition then aren't the ones the services use, so a reset would delete only
copies in RAM and the old password would come back once the partition binds again. The reset
waits, with its file and every file it would delete kept, and runs at the first boot without the
flag."""

import os

import pytest

from apply_support import IDENTITY, STATIC, apply  # noqa: F401 (apply is a fixture)
from fake_board import restarts, write


# The search for the partition writes a flag with no first word, and a reset waits for it too.
FLAGS = [
    "unbound: can't bind /var/lib/aes67-setup\n",
    "unchecked: e2fsck didn't check /dev/mmcblk0p3: exit 8\n",
    "no partition 3\n",
]


@pytest.mark.parametrize("flag", FLAGS)
def test_a_reset_waits_while_the_data_partition_is_unbound_unchecked_or_not_found(
    apply, board, flag
):
    board.page(address=STATIC)
    assert apply()[0] == 0
    state = os.path.join(board.gateway_state, "gateway-state.json")
    write(state, "{}\n")
    page_files = sorted(os.listdir(board.setup_state))
    reset = os.path.join(board.boot, "reset")
    write(reset, "")
    write(board.data_flag, flag)
    status, output, _ = apply()
    assert status == 0, output
    assert os.path.exists(reset)
    assert sorted(os.listdir(board.setup_state)) == page_files
    assert os.path.exists(state) and os.path.exists(IDENTITY)
    assert "stop aes67-netns.service" not in restarts()
    # The next boot binds the partition and leaves no flag, so the reset runs.
    os.unlink(board.data_flag)
    status, output, _ = apply()
    assert status == 0, output
    assert not os.path.exists(reset)
    assert os.listdir(board.setup_state) == []
    assert not os.path.exists(state)
