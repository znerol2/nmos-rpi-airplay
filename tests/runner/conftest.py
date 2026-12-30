"""Fixtures of the runner suite: a fake release for each test, and the group of ptp4l."""

import shutil
import subprocess
import tempfile

import pytest

from release import Release


@pytest.fixture(scope="session", autouse=True)
def ptp_group():
    """The runner gives its pmc folder to ptp4l's group, as on the gateway."""
    subprocess.run(["groupadd", "-f", "aes67-ptp"], check=True)


@pytest.fixture
def release():
    base = tempfile.mkdtemp(prefix="runner-")
    r = Release(base)
    yield r
    r.stop()
    shutil.rmtree(base, ignore_errors=True)
