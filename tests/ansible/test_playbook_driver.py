"""ansible/device.yml and the analog driver of the board model, with the sink settings that follow
it."""

import json
import os

from board_state import PI3
from playbook_support import PATCHED, install


def test_the_driver_follows_the_model_and_the_settings_override_it(board):
    assert install(board, "one")[0] == 0
    with open(PATCHED) as f:
        assert f.read() == "one"
    board.model(PI3)
    assert install(board, "one")[0] == 0
    assert not os.path.exists(PATCHED)
    board.settings({"aes67_sink_driver": "patched"})
    assert install(board, "one")[0] == 0
    assert os.path.exists(PATCHED)


def sink_defaults():
    with open("/etc/aes67-gateway/sink-defaults.json") as f:
        return json.load(f)


def test_the_sink_settings_follow_the_model_and_the_driver(board):
    assert install(board, "one")[0] == 0
    assert sink_defaults()["aes67_sink_tsched"] is True
    board.settings({"aes67_sink_driver": "stock"})
    status, output, _ = install(board, "one")
    assert status == 0, output
    assert sink_defaults() == {
        "aes67_sink_periods": 3,
        "aes67_sink_period_size": 480,
        "aes67_sink_headroom": 480,
        "aes67_sink_tsched": False,
    }
    assert install(board, "one")[2] == 0


def test_an_unknown_model_needs_the_setting(board):
    board.model("Raspberry Pi 5 Model B Rev 1.0")
    status, output, _ = install(board, "one")
    assert status != 0
    assert "set aes67_sink_driver" in output
