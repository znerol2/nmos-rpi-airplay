"""The access point's firewall rules, loaded into a network namespace that plays the gateway."""

import pytest

from firewall_net import (
    GATEWAY,
    LAN,
    LINKS,
    NAMESPACES,
    PHONE,
    WITH_INTERNET,
    arrives,
    in_ns,
    load,
    render,
    sh,
    wait_for_addresses,
)


@pytest.fixture(scope="module")
def network():
    for name in NAMESPACES:
        sh(f"ip netns add {name}")
    try:
        for command in LINKS:
            sh(command)
        wait_for_addresses()
        yield
    finally:
        for name in NAMESPACES:
            sh(f"ip netns delete {name}", check=False)


@pytest.fixture
def gateway(network):
    """The gateway with no rules, as the topology starts and as each test needs it."""
    in_ns(GATEWAY, "nft", "flush", "ruleset", check=True)


@pytest.mark.parametrize(
    "choices",
    [
        {},
        WITH_INTERNET,
        {"airplay_on_ethernet": True},
        {**WITH_INTERNET, "airplay_on_ethernet": True},
    ],
)
def test_nft_accepts_every_form(gateway, choices):
    result = in_ns(
        GATEWAY, "nft", "-c", "-f", "-", input=render(**choices), text=True, capture_output=True
    )
    assert result.returncode == 0, result.stderr


def test_the_topology_forwards_before_any_rule(gateway):
    # Without this, a blocked probe in the other tests could be a fault of the topology.
    assert arrives(PHONE, LAN, "192.0.2.1", 8080)
    assert arrives(LAN, PHONE, "10.42.0.2", 8080)
    assert arrives(PHONE, LAN, "10.0.0.1", 8080)
    assert arrives(PHONE, LAN, "192.0.2.1", 319, "udp")
    assert arrives(PHONE, LAN, "2001:db8:1::1", 8080)
    assert arrives(PHONE, GATEWAY, "192.0.2.254", 8080)
    assert arrives(PHONE, GATEWAY, "2001:db8:42::1", 8080)


def test_isolated_forwarding_from_and_to_wlan0_is_dropped(gateway):
    load()
    assert not arrives(PHONE, LAN, "192.0.2.1", 8080)
    assert not arrives(LAN, PHONE, "10.42.0.2", 8080)


def test_with_internet_the_lan_is_out_of_reach(gateway):
    load(**WITH_INTERNET)
    assert arrives(PHONE, LAN, "192.0.2.1", 8080)
    assert not arrives(PHONE, LAN, "10.0.0.1", 8080)
    assert not arrives(PHONE, LAN, "2001:db8:1::1", 8080)
    for port in (319, 320, 5004):
        assert not arrives(PHONE, LAN, "192.0.2.1", port, "udp")
    assert arrives(PHONE, LAN, "192.0.2.1", 5005, "udp")
    # The gateway's QoS script puts a packet with one of these as its source port in the stream's
    # top class.
    for port in (319, 320, 5004):
        assert not arrives(PHONE, LAN, "192.0.2.1", 5005, "udp", source_port=port)
    assert arrives(PHONE, LAN, "192.0.2.1", 5005, "udp", source_port=5006)
    # Nothing forwards a multicast packet without a multicast router, so the rule's text stands in.
    assert (
        "224.0.0.0/4"
        in in_ns(
            GATEWAY,
            "nft",
            "list",
            "chain",
            "inet",
            "aes67",
            "forward",
            capture_output=True,
            text=True,
        ).stdout
    )


def test_the_ethernet_side_gets_no_airplay_ports_unless_asked_for(gateway):
    load()
    assert not arrives(LAN, GATEWAY, "192.0.2.254", 7000)
    assert not arrives(LAN, GATEWAY, "192.0.2.254", 319, "udp")
    assert not arrives(LAN, GATEWAY, "192.0.2.254", 320, "udp")
    assert arrives(LAN, GATEWAY, "192.0.2.254", 7001)
    load(airplay_on_ethernet=True)
    assert arrives(LAN, GATEWAY, "192.0.2.254", 7000)
    assert arrives(LAN, GATEWAY, "192.0.2.254", 319, "udp")


def test_a_phone_reaches_the_access_point_but_no_other_address_of_the_host(gateway):
    load()
    assert arrives(PHONE, GATEWAY, "10.42.0.1", 80)
    assert not arrives(PHONE, GATEWAY, "192.0.2.254", 8080)


def test_a_phone_reaches_no_address_of_the_host_over_ipv6(gateway):
    load()
    assert not arrives(PHONE, GATEWAY, "2001:db8:42::1", 80)
    assert not arrives(PHONE, GATEWAY, "2001:db8:1::254", 8080)
    assert arrives(LAN, GATEWAY, "2001:db8:1::254", 8080)


def test_ssh_is_closed_on_wlan0_and_open_on_ethernet(gateway):
    load()
    assert not arrives(PHONE, GATEWAY, "10.42.0.1", 22)
    assert arrives(LAN, GATEWAY, "192.0.2.254", 22)


def test_a_reload_keeps_the_rules_of_other_tables_and_replaces_its_own(gateway):
    in_ns(GATEWAY, "nft", "add", "table", "inet", "other", check=True)
    load()
    load(**WITH_INTERNET)
    tables = in_ns(GATEWAY, "nft", "list", "tables", capture_output=True, text=True).stdout
    assert sorted(tables.split("\n")[:2]) == ["table inet aes67", "table inet other"]
    chain = in_ns(
        GATEWAY, "nft", "list", "chain", "inet", "aes67", "forward", capture_output=True, text=True
    ).stdout
    assert "224.0.0.0/4" in chain and chain.count("meta nfproto ipv6") == 2
