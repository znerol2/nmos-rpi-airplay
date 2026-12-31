"""The access-point role at image time, after the release is installed."""

import os
import subprocess

import pytest

from access_point_run import (
    FIREWALL,
    IMAGE_PLAY,
    NAME,
    NFTABLES_LINK,
    NM_STATE,
    run,  # noqa: F401 (run is a fixture)
)
from release import make_release, run_playbook


@pytest.fixture
def image(board, run):
    """The container as the image build leaves it before this role: with the release installed,
    the radio switched off in NetworkManager's state, and nftables.service enabled as a base
    image might."""
    release = make_release(os.path.join(board.base, "one.tar.gz"), "one")
    assert run_playbook(board.inventory(release), "image.yml")[0] == 0
    os.symlink("/usr/lib/systemd/system/nftables.service", NFTABLES_LINK)
    return run


def test_the_image_gets_the_radio_on_an_isolated_firewall_and_the_page_socket(image):
    status, output, _ = image.play(IMAGE_PLAY)
    assert status == 0, output
    with open(NM_STATE) as f:
        assert f.read().splitlines() == ["[main]", "WirelessEnabled=true"]
    assert not os.path.lexists(NFTABLES_LINK)
    with open(FIREWALL) as f:
        assert 'iifname "wlan0" counter drop' in f.read()
    requires = "/etc/systemd/system/NetworkManager.service.requires/aes67-firewall.service"
    assert os.path.islink(requires)
    assert (
        "aes67-setup"
        in subprocess.run(
            ["getent", "passwd", "aes67-setup"], text=True, capture_output=True
        ).stdout
    )
    for path in (
        "/etc/systemd/system/aes67-setup.socket",
        "/etc/systemd/system/aes67-reboot.service",
        "/etc/polkit-1/rules.d/50-aes67-setup.rules",
    ):
        assert os.path.isfile(path)
    wants = "/etc/systemd/system/sys-subsystem-net-devices-wlan0.device.wants/aes67-setup.socket"
    assert os.path.islink(wants)
    assert os.path.isfile(NAME)


def test_a_second_image_run_changes_nothing(image):
    assert image.play(IMAGE_PLAY)[0] == 0
    status, output, changed = image.play(IMAGE_PLAY)
    assert (status, changed) == (0, 0), output
