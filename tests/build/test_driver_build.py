"""The driver build needs a patch."""

import os
import subprocess

from buildfix import SCRIPTS

DRIVER_SCRIPT = os.path.join(SCRIPTS, "build-snd-bcm2835.sh")


def test_driver_build_needs_the_patch_file(tmp_path):
    env = dict(os.environ, WORK=str(tmp_path))
    command = ["sh", DRIVER_SCRIPT, str(tmp_path / "missing.patch"), str(tmp_path), str(tmp_path)]
    result = subprocess.run(command, env=env, capture_output=True, text=True)
    assert result.returncode != 0
    assert "patch file" in result.stderr
