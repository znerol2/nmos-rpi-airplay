"""Fixtures of the node suite. The node is built once per run. A test that needs other settings or
a saved state calls `launch`, which starts a gateway of its own. The `node` fixture in
test_smoke.py shares one gateway across that module."""

import os
import subprocess

import pytest

from gateway import Gateway
from helpers import REPO


@pytest.fixture(scope="session")
def node_binary():
    install = os.environ.get("NMOS_INSTALL")
    if not install:
        pytest.skip("NMOS_INSTALL is not set; see nmos/build/README.md to build nmos-cpp")
    out = os.path.join(os.environ["SCRATCH"], "node")
    subprocess.run(
        ["sh", os.path.join(REPO, "nmos", "build", "rebuild-node.sh")],
        check=True,
        env=dict(os.environ, NATIVE="1", REPO=REPO, OUT=out, NMOS_INSTALL=install),
    )
    return os.path.join(out, "build", "aes67-nmos")


@pytest.fixture
def launch(node_binary, tmp_path, request):
    """Gateway.start for a gateway of this test's own, which stops after the test. The node log is
    <SCRATCH>/node/<test name>.log."""
    log_path = os.path.join(os.environ["SCRATCH"], "node", request.node.name + ".log")
    gateway = Gateway(node_binary, str(tmp_path), log_path)

    def start(**kwargs):
        gateway.start(**kwargs)
        return gateway

    yield start
    gateway.stop()
