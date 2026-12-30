"""The serial in ansible/apply.yml: the whole CPU serial goes to the identity for the NMOS seed,
and a board that can't read its serial still gets its names, from a serial stored once on the
data partition."""

import os

from apply_support import IDENTITY, STATIC, apply, read  # noqa: F401 (apply is a fixture)


def test_the_identity_holds_the_whole_serial(apply, board):
    board.page(address=STATIC)
    status, output, _ = apply()
    assert status == 0, output
    assert "GATEWAY_SERIAL=10000000a1b2c3d4\n" in read(IDENTITY)


def test_a_board_without_a_serial_keeps_a_stored_one_across_boots(apply, board):
    os.unlink(os.path.join(board.tree, "serial-number"))
    board.page(address=STATIC)
    status, output, _ = apply()
    assert status == 0, output
    assert "holds no CPU serial" in output
    stored = read(os.path.join(board.data, "fallback-serial"))
    assert len(stored) == 16
    assert read(os.path.join(board.etc, "hostname")) == f"rpi3-airplay-{stored[-6:].lower()}\n"
    assert apply()[0] == 0
    assert read(os.path.join(board.data, "fallback-serial")) == stored
    assert f"GATEWAY_SERIAL={stored.lower()}\n" in read(IDENTITY)
