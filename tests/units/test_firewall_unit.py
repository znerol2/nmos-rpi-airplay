"""The firewall unit loads the rules, and reloads them without touching other tables."""

import os
import shutil
import subprocess

from firewall_net import render
from helpers import REPO
from systemd_fakes import show, systemctl


def test_the_unit_loads_and_reloads_the_rules_and_leaves_other_tables(units):
    unit = "/etc/systemd/system/aes67-firewall.service"
    rules = "/etc/aes67-gateway/firewall.nft"
    shutil.copy(os.path.join(REPO, "ansible/roles/access-point/files/aes67-firewall.service"), unit)
    os.makedirs(os.path.dirname(rules), exist_ok=True)
    try:
        with open(rules, "w") as f:
            f.write(render())
        systemctl("daemon-reload")
        systemctl("start", "aes67-firewall.service")
        subprocess.run(["nft", "add", "table", "inet", "other"], check=True)
        # The handler's command: a running unit reloads and doesn't restart.
        systemctl("reload-or-restart", "aes67-firewall.service")
        tables = subprocess.run(["nft", "list", "tables"], capture_output=True, text=True).stdout
        assert sorted(tables.splitlines()) == ["table inet aes67", "table inet other"]
        assert show("aes67-firewall.service", "ActiveState") == "active"
    finally:
        systemctl("stop", "aes67-firewall.service", check=False)
        for table in ("aes67", "other"):
            subprocess.run(["nft", "delete", "table", "inet", table], capture_output=True)
        for path in (unit, rules):
            os.unlink(path)
        systemctl("daemon-reload")
