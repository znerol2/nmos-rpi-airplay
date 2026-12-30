"""Runs scripts/aes67-settings.py for the settings tests."""

import json
import os
import subprocess

from helpers import REPO
from release import IDENTITY

HELPER = os.path.join(REPO, "scripts", "aes67-settings.py")
LEASE = "GATEWAY_LAN_IP=192.0.2.21\nGATEWAY_GW=192.0.2.254\n"


def run(*arguments, loaded=None):
    """loaded is the file where the modprobe hook names the driver that loaded."""
    env = dict(os.environ, AES67_SINK_LOADED=str(loaded or "/nonexistent"))
    command = ["python3", "-I", HELPER, *arguments]
    p = subprocess.run(command, capture_output=True, text=True, env=env)
    return p.returncode, p.stdout, p.stderr


def gateway(config, settings, identity=IDENTITY, indent=None, tested={}, lease=None, loaded=None):
    """Runs the helper. tested=None leaves out sink-defaults.json. lease is the text of the lease
    file; False names a lease file that doesn't exist, and None names none. loaded names the
    driver that the modprobe hook loaded."""
    (config / "identity.env").write_text(identity)
    (config / "settings.json").write_text(json.dumps(settings, indent=indent))
    if tested is not None:
        (config / "sink-defaults.json").write_text(json.dumps(tested))
    node, state = config / "node.json", "/run/aes67-gateway/state/gateway-state.json"
    given = [] if lease is None else [str(config / "lease.env")]
    if lease:
        (config / "lease.env").write_text(lease)
    marker = None
    if loaded:
        marker = config / "loaded"
        marker.write_text(loaded + "\n")
    return run("gateway", str(config), str(node), state, *given, loaded=marker)


def identity_command(config, text):
    (config / "identity.env").write_text(text)
    return run("identity", str(config))
