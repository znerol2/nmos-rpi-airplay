"""ansible/image.yml and ansible/device.yml against this container: what a first run sets up on the
board, and that a second run changes nothing. The release switch, the restarts and the driver are
in the other test_playbook_*.py files."""

import grp
import os
import pwd
import stat

from board_state import PI3
from playbook_support import (
    ARP_SETTINGS,
    GOVERNOR_RULE,
    HOME,
    ROOT_PATHS,
    TIMESYNCD,
    TURBO_RULE,
    install,
    release_of,
)
from release import run_playbook


def test_installs_the_release_and_sets_up_the_board(board):
    status, output, _ = install(board, "one")
    assert status == 0, output
    assert release_of("current") == "one"
    with open("/etc/aes67-gateway/identity.env") as f:
        identity = f.read()
    assert "GATEWAY_ID=b2c3d4\n" in identity
    assert "GATEWAY_MAC=02:aa:67:b2:c3:d4\n" in identity
    with open(GOVERNOR_RULE) as f:
        assert 'ATTR{cpufreq/scaling_governor}="performance"' in f.read()
    assert os.path.islink("/etc/systemd/system/multi-user.target.wants/aes67-gateway.service")
    with open("/etc/shadow") as f:
        assert f.read().startswith("root:!")
    with open("/etc/ssh/sshd_config.d/50-aes67-no-root-login.conf") as f:
        assert f.read() == "PermitRootLogin no\n"
    assert "reboot the board" in output


def test_a_board_with_the_usb_ethernet_chip_turns_off_receive_batching(board):
    assert install(board, "one")[0] == 0
    with open(TURBO_RULE) as f:
        rule = f.read()
    assert 'DRIVERS=="smsc95xx"' in rule
    assert "echo N >" in rule and "/sys/module/smsc95xx/parameters/turbo_mode" in rule


def test_the_tuning_report_lists_receive_batching(board):
    status, output, _ = install(board, "one")
    assert status == 0, output
    assert "Ethernet receive batching off: not needed on this board" in output


def test_each_interface_answers_arp_only_for_its_own_address(board):
    assert install(board, "one")[0] == 0
    with open(ARP_SETTINGS) as f:
        lines = f.read().splitlines()
    assert "net.ipv4.conf.all.arp_ignore = 1" in lines
    assert "net.ipv4.conf.all.arp_announce = 2" in lines


def test_the_host_is_named_after_the_gateway_from_the_next_boot(board):
    assert install(board, "one")[0] == 0
    with open(os.path.join(board.etc, "hostname")) as f:
        assert f.read() == "rpi4-airplay-b2c3d4\n"
    with open(os.path.join(board.etc, "hosts")) as f:
        assert f.read() == "127.0.0.1\tlocalhost\n127.0.1.1\trpi4-airplay-b2c3d4\n"
    with open("/etc/aes67-gateway/identity.env") as f:
        identity = f.read()
    assert "GATEWAY_NAME=rpi4-airplay-b2c3d4\n" in identity
    assert 'GATEWAY_AIRPLAY_NAME="rpi4-airplay-b2c3d4"\n' in identity


def test_the_name_holds_the_board_generation(board):
    board.model(PI3)
    assert install(board, "one")[0] == 0
    with open(os.path.join(board.etc, "hostname")) as f:
        assert f.read() == "rpi3-airplay-b2c3d4\n"


def test_a_loopback_line_that_names_the_host_stays(board):
    # cloud-init writes this form at each boot where Raspberry Pi Imager set the card up.
    hosts = "127.0.0.1\tlocalhost\n127.0.1.1 rpi4-airplay-b2c3d4 gateway\n"
    with open(os.path.join(board.etc, "hosts"), "w") as f:
        f.write(hosts)
    assert install(board, "one")[0] == 0
    with open(os.path.join(board.etc, "hosts")) as f:
        assert f.read() == hosts


def test_ptp4l_is_the_only_clock_writer_from_the_next_boot(board):
    # Raspberry Pi OS starts systemd-timesyncd, and the gateway refuses to run beside it.
    assert install(board, "one")[0] == 0
    assert os.readlink(TIMESYNCD) == "/dev/null"


def test_the_status_writer_gets_its_own_user_in_ptp4ls_group(board):
    """dbus-daemon drops a dynamic user's connection, so the writer's systemctl needs a real one."""
    status, output, _ = install(board, "one")
    assert status == 0, output
    writer = pwd.getpwnam("aes67-status")
    assert writer.pw_shell == "/usr/sbin/nologin"
    assert "aes67-status" in grp.getgrnam("aes67-ptp").gr_mem


def test_nqptp_of_the_release_starts_at_boot(board):
    status, output, _ = install(board, "one")
    assert status == 0, output
    assert os.path.exists("/etc/systemd/system/aes67-nqptp.service")
    assert os.path.islink("/etc/systemd/system/multi-user.target.wants/aes67-nqptp.service")


def test_a_package_the_release_needs_is_installed_or_the_install_stops(board):
    status, output, _ = install(board, "one", packages=["no-such-package-for-the-gateway"])
    assert status != 0
    assert "no-such-package-for-the-gateway" in output
    assert not os.path.lexists(os.path.join(HOME, "current"))


def test_a_second_run_changes_nothing(board):
    assert install(board, "one")[0] == 0
    status, output, changed = run_playbook(board.inventory(os.path.join(board.base, "one.tar.gz")))
    assert (status, changed) == (0, 0), output


def test_root_runs_nothing_another_user_can_change(board):
    assert install(board, "one")[0] == 0
    for top in ROOT_PATHS:
        for folder, folders, files in os.walk(top):
            for path in [folder] + [os.path.join(folder, name) for name in files]:
                info = os.lstat(path)
                if stat.S_ISLNK(info.st_mode):
                    continue
                assert info.st_uid == 0, path
                assert not info.st_mode & (stat.S_IWGRP | stat.S_IWOTH), path
