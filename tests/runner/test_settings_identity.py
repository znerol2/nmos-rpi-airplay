"""scripts/aes67-settings.py: the identity values, and the address that a DHCP lease gives."""

import json

import pytest

from release import DHCP_IDENTITY, IDENTITY
from settings_cli import LEASE, gateway, identity_command


def test_identity_in_dhcp_mode_needs_no_lease(tmp_path):
    status, out, err = identity_command(tmp_path, DHCP_IDENTITY)
    assert status == 0, err
    assert "MODE=dhcp\n" in out
    assert "MVMAC=00:00:5e:00:53:21\n" in out


def test_identity_gives_the_mac_in_static_mode_too(tmp_path):
    status, out, err = identity_command(tmp_path, IDENTITY)
    assert status == 0, err
    assert "MODE=static\n" in out
    assert "MVMAC=00:00:5e:00:53:21\n" in out


def test_the_gateway_takes_its_address_and_router_from_the_lease(tmp_path):
    status, out, err = gateway(tmp_path, {}, DHCP_IDENTITY, lease=LEASE)
    assert status == 0, err
    assert "LANIP=192.0.2.21\n" in out
    assert "GW=192.0.2.254\n" in out
    assert "GROUP=239.2.21.1\n" in out
    assert json.loads((tmp_path / "node.json").read_text())["host_address"] == "192.0.2.21"


@pytest.mark.parametrize("lease", [None, False], ids=["no file named", "file missing"])
def test_the_gateway_without_a_lease_says_so(tmp_path, lease):
    status, _, err = gateway(tmp_path, {}, DHCP_IDENTITY, lease=lease)
    assert status == 2
    assert "no DHCP lease" in err


def test_a_lease_with_a_router_in_another_network_is_refused(tmp_path):
    lease = "GATEWAY_LAN_IP=192.0.2.21\nGATEWAY_GW=192.0.3.1\n"
    status, _, err = gateway(tmp_path, {}, DHCP_IDENTITY, lease=lease)
    assert status == 2
    assert "lease.env: GATEWAY_GW 192.0.3.1 is outside 192.0.2.21/24" in err


@pytest.mark.parametrize(
    "prefix, router", [("23", "192.0.3.1"), ("16", "192.0.200.1")], ids=["a /23", "a /16"]
)
def test_a_lease_with_a_wider_subnet_takes_a_router_outside_the_24(tmp_path, prefix, router):
    lease = f"GATEWAY_LAN_IP=192.0.2.21\nGATEWAY_GW={router}\nGATEWAY_PREFIX={prefix}\n"
    status, out, err = gateway(tmp_path, {}, DHCP_IDENTITY, lease=lease)
    assert status == 0, err
    assert f"GW={router}\n" in out


def test_a_router_outside_the_leases_subnet_is_refused(tmp_path):
    lease = "GATEWAY_LAN_IP=192.0.2.21\nGATEWAY_GW=192.0.4.1\nGATEWAY_PREFIX=23\n"
    status, _, err = gateway(tmp_path, {}, DHCP_IDENTITY, lease=lease)
    assert status == 2
    assert "GATEWAY_GW 192.0.4.1 is outside 192.0.2.21/23" in err


def test_a_lease_prefix_that_is_no_prefix_is_refused(tmp_path):
    lease = "GATEWAY_LAN_IP=192.0.2.21\nGATEWAY_GW=192.0.2.1\nGATEWAY_PREFIX=255.255.255.0\n"
    status, _, err = gateway(tmp_path, {}, DHCP_IDENTITY, lease=lease)
    assert status == 2
    assert "GATEWAY_PREFIX" in err


def test_a_31_lease_takes_the_other_end_of_the_pair_as_router(tmp_path):
    lease = "GATEWAY_LAN_IP=192.0.2.21\nGATEWAY_GW=192.0.2.20\nGATEWAY_PREFIX=31\n"
    status, out, err = gateway(tmp_path, {}, DHCP_IDENTITY, lease=lease)
    assert status == 0, err
    assert "GW=192.0.2.20\n" in out


def test_a_31_lease_with_its_own_address_as_router_is_refused(tmp_path):
    lease = "GATEWAY_LAN_IP=192.0.2.21\nGATEWAY_GW=192.0.2.21\nGATEWAY_PREFIX=31\n"
    status, _, err = gateway(tmp_path, {}, DHCP_IDENTITY, lease=lease)
    assert status == 2
    assert "GATEWAY_GW" in err


@pytest.mark.parametrize("prefix", ["0", "32"])
def test_a_lease_prefix_of_0_or_32_is_refused(tmp_path, prefix):
    lease = f"GATEWAY_LAN_IP=192.0.2.21\nGATEWAY_GW=192.0.2.20\nGATEWAY_PREFIX={prefix}\n"
    status, _, err = gateway(tmp_path, {}, DHCP_IDENTITY, lease=lease)
    assert status == 2
    assert "GATEWAY_PREFIX" in err


def test_the_whole_serial_reaches_the_node_for_its_seed(tmp_path):
    identity = IDENTITY + "GATEWAY_SERIAL=10000000ab123abc\n"
    status, _, err = gateway(tmp_path, {}, identity)
    assert status == 0, err
    assert json.loads((tmp_path / "node.json").read_text())["aes67_serial"] == "10000000ab123abc"


@pytest.mark.parametrize("serial", ["10000000a1b2c3d4", "123abc", "1000000zz0123abc"])
def test_a_serial_that_isnt_the_ids_whole_serial_is_refused(tmp_path, serial):
    status, _, err = identity_command(tmp_path, IDENTITY + f"GATEWAY_SERIAL={serial}\n")
    assert status == 2
    assert "GATEWAY_SERIAL" in err
