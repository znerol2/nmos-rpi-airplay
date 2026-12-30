"""aes67-dhcp.service under systemd: a lease from a real DHCP server over a veth pair, the client
in the namespace after each restart of its unit, and no client in static mode. The fake namespace
script makes the veth pair, with the server's end in the host's namespace."""

import os
import subprocess
import tempfile

import pytest

from systemd_fakes import (
    SERVER_LINK,
    STEER,
    fake_lines,
    show,
    systemctl,
    wait_until,
    write,
    write_identity,
)

DHCP_IDENTITY = "GATEWAY_LAN_IP=dhcp\n"
LEASE = "/run/aes67-dhcp/lease.env"
SERVER_CONFIG = """start {ip}
end {ip}
interface {link}
lease_file /tmp/aes67-test-leases-{ip}
opt subnet 255.255.255.0
opt router 192.0.2.254
"""


@pytest.fixture
def server(fakes):
    """Makes the fake namespace script add the server's end of the link, and runs udhcpd on it
    once the link exists. restart(ip) starts the server again, to give the address ip, after the
    link has been remade."""
    write(f"{STEER}/server", "", 0o644)
    config = tempfile.NamedTemporaryFile("w", suffix=".conf", delete=False)
    config.close()
    running = []

    def restart(ip="192.0.2.50"):
        for old in running:
            old.kill()
            old.wait()
        with open(config.name, "w") as f:
            f.write(SERVER_CONFIG.format(ip=ip, link=SERVER_LINK))
        running[:] = [subprocess.Popen(["udhcpd", "-f", config.name])]

    yield restart
    for old in running:
        old.kill()
        old.wait()
    os.unlink(config.name)


def lease():
    with open(LEASE) as f:
        return f.read()


def netns_of(pid):
    return os.readlink(f"/proc/{pid}/ns/net")


def client_pid():
    """The client's PID once it runs udhcpc. A simple unit is active as soon as systemd forks, and
    the child, named "(udhcpc)", enters the namespace before it runs udhcpc. If it can't enter it,
    the unit fails. So only udhcpc's namespace says where the client runs, and it doesn't change."""
    pid = []

    def runs_udhcpc():
        pid[:] = [show("aes67-dhcp", "MainPID")]
        try:
            with open(f"/proc/{pid[0]}/comm") as f:
                return f.read().strip() == "udhcpc"
        except FileNotFoundError:
            return False

    assert wait_until(runs_udhcpc, 10)
    return pid[0]


def namespace_file():
    """What /proc/PID/ns/net reads for a process in the namespace that /run/netns/aes67-mv holds."""
    return f"net:[{os.stat('/run/netns/aes67-mv').st_ino}]"


def test_the_client_gets_a_lease_and_applies_it_in_the_namespace(fakes, server):
    write_identity(DHCP_IDENTITY)
    systemctl("start", "aes67-netns")
    server()
    assert wait_until(lambda: os.path.exists(LEASE), 30)
    assert lease() == "GATEWAY_LAN_IP=192.0.2.50\nGATEWAY_GW=192.0.2.254\nGATEWAY_PREFIX=24\n"
    addresses = subprocess.run(
        ["ip", "-n", "aes67-mv", "-4", "addr", "show", "dev", "ptpmv0"],
        capture_output=True,
        text=True,
    ).stdout
    assert "inet 192.0.2.50/24" in addresses
    routes = subprocess.run(
        ["ip", "-n", "aes67-mv", "route", "show", "default"], capture_output=True, text=True
    ).stdout
    assert "default via 192.0.2.254 dev ptpmv0" in routes
    assert os.stat(LEASE).st_mode & 0o044 == 0o044, "the gateway's user must read the lease"


def test_the_client_runs_in_the_new_namespace_after_the_namespace_unit_restarts(fakes, server):
    write_identity(DHCP_IDENTITY)
    systemctl("start", "aes67-netns")
    server()
    assert wait_until(lambda: os.path.exists(LEASE), 30)
    old_pid = show("aes67-dhcp", "MainPID")
    systemctl("restart", "aes67-netns")
    server()
    assert wait_until(lambda: show("aes67-dhcp", "MainPID") not in ("0", old_pid), 10)
    # The old namespace's number can come back for the new one, so only the new one is checked.
    assert netns_of(client_pid()) == namespace_file()
    assert wait_until(lambda: os.path.exists(LEASE), 30)


def addresses():
    return subprocess.run(
        ["ip", "-n", "aes67-mv", "-4", "addr", "show", "dev", "ptpmv0"],
        capture_output=True,
        text=True,
    ).stdout


def test_a_lease_with_a_new_address_replaces_the_old_one_on_the_interface(fakes, server):
    write_identity(DHCP_IDENTITY)
    systemctl("start", "aes67-netns")
    server()
    assert wait_until(lambda: os.path.exists(LEASE), 30)
    assert "inet 192.0.2.50/24" in addresses()
    server("192.0.2.51")
    systemctl("restart", "aes67-dhcp")
    assert wait_until(lambda: os.path.exists(LEASE) and "192.0.2.51" in lease(), 30)
    assert "inet 192.0.2.51/24" in addresses()
    assert "192.0.2.50" not in addresses()
    assert "inet 169.254.77.1/16" in addresses(), "the placeholder stays"


def test_the_lease_address_has_no_label_so_the_node_finds_it_on_ptpmv0(fakes, server):
    """getifaddrs names a labelled address by its label, and the node looks for ptpmv0."""
    write_identity(DHCP_IDENTITY)
    systemctl("start", "aes67-netns")
    server()
    assert wait_until(lambda: os.path.exists(LEASE), 30)
    assert "inet 192.0.2.50/24" in addresses()
    assert "ptpmv0:" not in addresses()


def test_a_retry_of_the_namespace_unit_leaves_the_client_in_the_new_namespace(fakes, server):
    write_identity(DHCP_IDENTITY)
    write(f"{STEER}/netns-fails", "", 0o644)
    systemctl("start", "--no-block", "aes67-netns")
    assert wait_until(lambda: fake_lines("netns failed"), 5)
    os.unlink(f"{STEER}/netns-fails")
    assert wait_until(lambda: show("aes67-netns", "ActiveState") == "active", 10)
    server()
    assert wait_until(lambda: show("aes67-dhcp", "ActiveState") == "active", 10)
    assert netns_of(client_pid()) == namespace_file()
    assert wait_until(lambda: os.path.exists(LEASE), 30)
    failed = systemctl("list-units", "--failed", "--plain", "--no-legend").stdout
    assert failed.strip() == "", failed


def test_the_client_does_not_run_as_root(fakes):
    assert show("aes67-dhcp", "DynamicUser") == "yes"
    assert show("aes67-dhcp", "RuntimeDirectory") == "aes67-dhcp"


def test_the_client_keeps_only_three_capabilities(fakes):
    wanted = {"cap_net_admin", "cap_net_raw", "cap_net_bind_service"}
    for kind in ("AmbientCapabilities", "CapabilityBoundingSet"):
        assert set(show("aes67-dhcp", kind).split()) == wanted, kind


def test_static_mode_starts_no_client(fakes):
    systemctl("start", "aes67-netns")
    assert wait_until(lambda: show("aes67-netns", "ActiveState") == "active", 10)
    assert show("aes67-dhcp", "LoadState") == "loaded"
    assert wait_until(lambda: show("aes67-dhcp", "Result") == "exec-condition", 10)
    assert show("aes67-dhcp", "ActiveState") == "inactive"
    assert not os.path.exists(LEASE)
