"""The gateway's units on the data partition, mounted as the initramfs mounts it: systemd gives
each service's folder its owner, the service writes its files there, and the storm snapshots go to
the logs folder, which stays in RAM on the appliance."""

import os
import pwd

from systemd_fakes import show, systemctl, wait_until


def owner(path):
    return pwd.getpwuid(os.stat(path).st_uid).pw_name


def test_the_gateway_writes_its_state_to_its_folder_on_the_data_partition(fakes, data_partition):
    systemctl("start", "aes67-gateway")
    assert wait_until(lambda: show("aes67-gateway", "ActiveState") == "active", 10)
    folder = os.path.join(data_partition, "gateway")
    assert owner(folder) == "aes67-gateway"
    assert os.stat(folder).st_mode & 0o7777 == 0o755
    assert owner(os.path.join(folder, "runner-state")) == "aes67-gateway"


def test_the_storm_snapshots_go_to_the_logs_folder(units):
    assert show("aes67-gateway", "LogsDirectory") == "aes67-gateway"
