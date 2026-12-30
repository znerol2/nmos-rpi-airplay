"""Fixtures of the playbook suite. The playbooks run against this container, which stands in for a
board (see fake_board.py). It removes what the playbooks installed after each test. The container is
thrown away after the run."""

import pytest

from board_state import Board
from fake_board import fake_board, remove_installed


@pytest.fixture
def board(tmp_path):
    remove_installed()
    fake_board()
    yield Board(str(tmp_path))
    remove_installed()
