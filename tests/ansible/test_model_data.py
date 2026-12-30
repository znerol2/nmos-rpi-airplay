"""ansible/roles/device/vars/main.yml: every sink setting that a model and driver were tested with
is a key and a value that scripts/aes67-settings.py accepts, so a typo fails here and not on a
board."""

import importlib.util
import os

import pytest
import yaml

from helpers import REPO


def load_settings_helper():
    path = os.path.join(REPO, "scripts", "aes67-settings.py")
    spec = importlib.util.spec_from_file_location("aes67_settings", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sink_settings_by_model():
    """Each model and driver with its sink settings."""
    with open(os.path.join(REPO, "ansible", "roles", "device", "vars", "main.yml")) as f:
        models = yaml.safe_load(f)["models"]
    return [
        pytest.param(values, id=f"{model}, {driver}")
        for model, facts in models.items()
        for driver, values in facts.get("sink_settings", {}).items()
    ]


HELPER = load_settings_helper()


@pytest.mark.parametrize("values", sink_settings_by_model())
def test_each_tested_sink_setting_is_one_the_gateway_accepts(values):
    sink_keys = {key for key in HELPER.GATEWAY_SETTINGS if key.startswith("aes67_sink_")}
    assert set(values) <= sink_keys
    # A value the gateway can't use ends the helper with exit status 2.
    HELPER.gateway_variables({}, "settings.json", values, "sink-defaults.json")
