"""What ansible/apply.yml makes good after a power cut or a failed step: an empty SSH host key is
made again, a reset that stopped halfway runs again at the next boot, and settings without a page
password count as not set up."""

import os

from apply_support import IDENTITY, KEYFILE, SSH_KEY, STATIC, apply, read  # noqa: F401
from fake_board import STOP_FAILS, restarts, write

HOST_KEY = "ssh/ssh_host_ed25519_key"


def test_an_empty_host_key_is_made_again(apply, board):
    key = os.path.join(board.data, HOST_KEY)
    write(key, "")
    board.page(ssh_key=SSH_KEY)
    status, output, _ = apply()
    assert status == 0, output
    assert read(key).startswith("fake ed25519 key\n")


def test_a_reset_that_stops_halfway_runs_again_at_the_next_boot(apply, board):
    board.page(address=STATIC)
    assert apply()[0] == 0
    state = os.path.join(board.gateway_state, "gateway-state.json")
    write(state, "{}\n")
    reset = os.path.join(board.boot, "reset")
    write(reset, "")
    write(STOP_FAILS, "")
    assert apply()[0] != 0
    assert os.path.exists(reset)
    assert os.path.exists(state)
    os.unlink(STOP_FAILS)
    status, output, _ = apply()
    assert status == 0, output
    assert restarts().count("stop aes67-netns.service") == 2
    assert not os.path.exists(state)
    assert not os.path.exists(reset)


def test_settings_without_a_password_are_removed_and_the_access_point_stays_open(apply, board):
    board.page(address=STATIC, ssh_key=SSH_KEY)
    os.unlink(os.path.join(board.setup_state, "password"))
    status, output, _ = apply()
    assert status == 0, output
    assert os.listdir(board.setup_state) == []
    assert not os.path.exists(IDENTITY)
    assert "[wifi-security]" not in read(KEYFILE)
