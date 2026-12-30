"""scripts/aes67-dhcp-event.sh, the script udhcpc runs for each lease event, run with a fake ip."""

import os
import subprocess

from systemd_fakes import RELEASE


def test_a_renewed_lease_keeps_its_address(tmp_path):
    """With a fake ip that lists the lease's address and logs every call."""
    calls = tmp_path / "calls"
    listing = "2: ptpmv0 inet 192.0.2.50/24 brd 192.0.2.255 scope global ptpmv0"
    fake = tmp_path / "ip"
    fake.write_text(
        f'#!/bin/sh\necho "$*" >> {calls}\ncase "$*" in *" show "*) echo "{listing}";; esac\n'
    )
    fake.chmod(0o755)
    env = dict(
        os.environ,
        PATH=f"{tmp_path}:{os.environ['PATH']}",
        RUNTIME_DIRECTORY=str(tmp_path),
        interface="ptpmv0",
        ip="192.0.2.50",
        mask="24",
        router="192.0.2.254",
    )
    script = f"{RELEASE}/scripts/aes67-dhcp-event.sh"
    assert subprocess.run([script, "renew"], env=env).returncode == 0
    assert "addr del" not in calls.read_text()
    assert "addr replace 192.0.2.50/24 dev ptpmv0" in calls.read_text().splitlines()


def test_a_lost_lease_is_logged_and_the_lease_file_stays(tmp_path):
    (tmp_path / "lease.env").write_text("GATEWAY_LAN_IP=192.0.2.50\n")
    script = f"{RELEASE}/scripts/aes67-dhcp-event.sh"
    env = dict(os.environ, RUNTIME_DIRECTORY=str(tmp_path), interface="ptpmv0")
    p = subprocess.run([script, "leasefail"], env=env, capture_output=True, text=True)
    assert p.returncode == 0
    assert "leasefail" in p.stderr
    assert os.listdir(tmp_path) == ["lease.env"]
    assert (tmp_path / "lease.env").read_text() == "GATEWAY_LAN_IP=192.0.2.50\n"


def test_the_lease_file_names_the_leases_prefix(tmp_path):
    fake = tmp_path / "ip"
    fake.write_text("#!/bin/sh\n")
    fake.chmod(0o755)
    env = dict(
        os.environ,
        PATH=f"{tmp_path}:{os.environ['PATH']}",
        RUNTIME_DIRECTORY=str(tmp_path),
        interface="ptpmv0",
        ip="192.0.2.50",
        mask="23",
        router="192.0.3.1",
    )
    script = f"{RELEASE}/scripts/aes67-dhcp-event.sh"
    assert subprocess.run([script, "bound"], env=env).returncode == 0
    lease = (tmp_path / "lease.env").read_text()
    assert lease == "GATEWAY_LAN_IP=192.0.2.50\nGATEWAY_GW=192.0.3.1\nGATEWAY_PREFIX=23\n"
