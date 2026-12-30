"""What the apply tests share: the paths the apply writes, and a board with the appliance installed
on it, whose apply.yml run the tests start."""

import json
import os

import pytest

from board_state import PI3
from release import make_release, run_playbook

SSH_KEY = "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA host"
AUTHORIZED = "/etc/ssh/authorized_keys/gateway"
IDENTITY = "/etc/aes67-gateway/identity.env"
SETTINGS = "/etc/aes67-gateway/settings.json"
SSH_LINK = "/etc/systemd/system/multi-user.target.wants/ssh.service"
KEYFILE = "/etc/NetworkManager/system-connections/aes67-ap.nmconnection"
FIREWALL = "/etc/aes67-gateway/firewall.nft"
REGDOM = "/etc/modprobe.d/aes67-regdom.conf"
STATIC = {"ip": "192.0.2.21", "router": "192.0.2.254"}


def read(path):
    with open(path) as f:
        return f.read()


def installed(board, replace=None):
    """Installs the appliance on a Pi 3, and returns a function that runs apply.yml and gives its
    exit status, output and changed tasks. replace swaps files of the release."""
    release = make_release(os.path.join(board.base, "one.tar.gz"), "one", replace=replace)
    # The page gives the address, not the inventory.
    inventory = board.inventory(release, gateway_lan_ip=None, gateway_router=None)
    assert run_playbook(inventory, "appliance.yml")[0] == 0
    board.model(PI3)
    return lambda: run_playbook(inventory, "apply.yml")


@pytest.fixture
def apply(board):
    return installed(board)


def node_settings():
    return json.loads(read(SETTINGS))
