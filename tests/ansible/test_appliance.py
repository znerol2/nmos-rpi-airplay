"""ansible/appliance.yml, which the image build runs in the image's root folder, against this
container: it installs the release and the units as image.yml does, and a second run changes
nothing."""

import glob
import os
import shutil
import subprocess

from board_state import CMDLINE
from fake_board import initramfs_runs
from release import make_release, run_playbook

HOME = "/opt/aes67-gateway"


def install(board):
    release = make_release(os.path.join(board.base, "one.tar.gz"), "one")
    return run_playbook(board.inventory(release), "appliance.yml")


def test_installs_the_release_and_the_units(board):
    status, output, _ = install(board)
    assert status == 0, output
    assert os.path.isfile(f"{HOME}/current/bin/rtp_rx")
    assert os.path.islink("/etc/systemd/system/multi-user.target.wants/aes67-gateway.service")


def test_a_second_run_changes_nothing(board):
    assert install(board)[0] == 0
    status, output, changed = install(board)
    assert (status, changed) == (0, 0), output


def test_it_installs_the_access_point_and_the_setup_socket(board):
    nftables = "/etc/systemd/system/multi-user.target.wants/nftables.service"
    os.symlink("/usr/lib/systemd/system/nftables.service", nftables)
    status, output, _ = install(board)
    assert status == 0, output
    requires = "/etc/systemd/system/NetworkManager.service.requires/aes67-firewall.service"
    assert os.path.islink(requires)
    assert os.path.isfile("/etc/systemd/system/aes67-setup.socket")
    assert not os.path.lexists(nftables)


def test_it_leaves_the_board_setup_to_device_yml(board):
    # Only the board's own playbook sets the host name and the sink settings.
    assert install(board)[0] == 0
    assert not os.path.exists("/etc/aes67-gateway/identity.env")


def read(path):
    with open(path) as f:
        return f.read()


def test_sudo_and_the_base_image_user_are_gone_and_the_maintenance_user_has_no_password(board):
    status, output, _ = install(board)
    assert status == 0, output
    assert shutil.which("sudo") is None
    passwd = [line.split(":") for line in read("/etc/passwd").splitlines()]
    assert [entry[0] for entry in passwd if entry[2] == "1000"] == ["gateway"]
    assert "pi" not in [entry[0] for entry in passwd]
    shadow = dict(line.split(":")[:2] for line in read("/etc/shadow").splitlines())
    assert shadow["gateway"] == "*"
    groups = subprocess.run(["id", "-nG", "gateway"], capture_output=True, text=True).stdout
    assert "systemd-journal" in groups.split()


def test_ssh_takes_only_the_maintenance_user_with_a_key(board):
    assert install(board)[0] == 0
    options = read("/etc/ssh/sshd_config.d/50-aes67-appliance.conf").split("\n")
    assert "PasswordAuthentication no" in options
    assert "AllowUsers gateway" in options
    # The keys live where only root can change them, not in the user's home.
    assert "AuthorizedKeysFile /etc/ssh/authorized_keys/%u" in options
    # The host key survives a reboot on the data partition, and sshd reads no other.
    assert f"HostKey {board.data}/ssh/ssh_host_ed25519_key" in options


def test_the_base_images_host_key_units_are_masked(board):
    assert install(board)[0] == 0
    for unit in ("regenerate_ssh_host_keys", "sshd-keygen"):
        assert os.readlink(f"/etc/systemd/system/{unit}.service") == "/dev/null"


def test_cloud_init_is_off_and_the_boot_partition_keeps_its_cloud_files(board):
    assert install(board)[0] == 0
    assert os.path.exists("/etc/cloud/cloud-init.disabled")
    assert os.path.exists(os.path.join(board.boot, "user-data"))
    # Imager's systemd.run= line needs this generator.
    assert not os.path.islink("/etc/systemd/system/systemd-run-generator.service")


def test_the_live_shairport_sync_is_masked(board):
    assert install(board)[0] == 0
    assert os.readlink("/etc/systemd/system/shairport-sync.service") == "/dev/null"


def test_the_root_is_an_overlay_in_ram(board):
    assert install(board)[0] == 0
    conf = read(os.path.join(board.etc, "overlayroot.local.conf"))
    assert 'overlayroot="tmpfs:swap=0,recurse=0"\n' in conf
    assert 'overlayroot_cfgdisk="disabled"\n' in conf
    initramfs = read(os.path.join(board.etc, "initramfs-tools", "initramfs.conf"))
    assert "MODULES=most\n" in initramfs
    assert "COMPRESS=gzip\n" in initramfs
    assert initramfs_runs() == ["-u -k all"]


def test_the_initramfs_mounts_the_data_partition_after_overlayroot(board):
    assert install(board)[0] == 0
    tools = os.path.join(board.etc, "initramfs-tools")
    boot = read(os.path.join(tools, "scripts", "init-bottom", "aes67-data"))
    assert 'PREREQ="overlayroot"\n' in boot
    finder = 'sh /scripts/aes67-data-device.sh "${rootmnt}/media/root-ro"'
    lines = (
        f"sh /scripts/aes67-twin-cards.sh {board.data_flag} &&",
        f"device=$({finder} {board.data_flag}) &&",
        f'echo "$device" >{board.data_device_file} &&',
        f'sh /scripts/aes67-data.sh "${{rootmnt}}" "$device" {board.data_flag} ||',
    )
    places = [boot.find(line) for line in lines]
    assert -1 not in places and places == sorted(places), boot
    assert 'mount -o remount,size=64M "${rootmnt}/media/root-rw" ||' in boot
    hook = read(os.path.join(tools, "hooks", "aes67-data"))
    assert 'copy_file script "/opt/aes67-gateway/current/scripts/$script"' in hook
    assert "aes67-twin-cards.sh aes67-data.sh aes67-data-device.sh" in hook
    assert "for tool in e2fsck blkid wipefs; do" in hook
    sink = read(os.path.join(tools, "hooks", "aes67-sink"))
    assert "-name 'snd-bcm2835.ko*'" in sink
    for script in ("scripts/init-bottom/aes67-data", "hooks/aes67-data", "hooks/aes67-sink"):
        assert os.stat(os.path.join(tools, script)).st_mode & 0o777 == 0o755
    assert os.path.isdir(board.data)


def test_the_journal_stays_in_ram_and_small(board):
    assert install(board)[0] == 0
    journald = read(os.path.join(board.etc, "systemd", "journald.conf.d", "50-aes67.conf"))
    assert journald == "[Journal]\nStorage=volatile\nRuntimeMaxUse=16M\n"
    assert os.readlink("/etc/systemd/system/rpi-setup-loop@var-swap.service") == "/dev/null"


def test_the_analog_driver_follows_the_model_at_each_load(board):
    assert install(board)[0] == 0
    table = read("/etc/aes67-gateway/sink-driver").splitlines()
    assert "Raspberry Pi 4 Model B=patched" in table
    assert "Raspberry Pi 3 Model B=stock" in table
    hook = "/opt/aes67-gateway/current/scripts/aes67-sink-driver.sh"
    install_line = f"install snd_bcm2835 /bin/sh {hook} $CMDLINE_OPTS\n"
    assert read("/etc/modprobe.d/aes67-sink.conf") == install_line


def test_the_first_boot_enables_no_unit_that_a_package_installed(board):
    # Under overlayroot the first boot's preset run succeeds. Without "disable *", it would enable
    # every installed unit, the firewall's included, and SSH before there is a key.
    assert install(board)[0] == 0
    assert read("/etc/systemd/system-preset/00-aes67.preset") == "disable *\n"


def test_the_stock_root_resize_is_off_and_the_rest_of_the_command_line_stays(board):
    assert install(board)[0] == 0
    cmdline = read(os.path.join(board.boot, "cmdline.txt"))
    assert cmdline == CMDLINE.replace(" resize", "")


def test_the_remount_and_the_growth_of_the_root_skip_under_the_overlay(board):
    assert install(board)[0] == 0
    for unit in ("systemd-remount-fs", "systemd-growfs-root"):
        dropin = read(f"/etc/systemd/system/{unit}.service.d/50-aes67-overlay.conf")
        assert "ConditionPathIsMountPoint=!/media/root-ro\n" in dropin


def test_the_apply_starts_at_boot_and_nothing_grows_the_data_partition(board):
    assert install(board)[0] == 0
    wants = "/etc/systemd/system/multi-user.target.wants"
    assert os.path.islink(f"{wants}/aes67-apply.service")
    assert glob.glob("/etc/systemd/system/**/aes67-grow-data*", recursive=True) == []
    unit = read("/etc/systemd/system/aes67-apply.service")
    assert "Before=aes67-netns.service" in unit
    requires = "/etc/systemd/system/aes67-netns.service.requires/aes67-apply.service"
    assert os.path.islink(requires)
    assert "RemainAfterExit" not in unit.replace("# Not RemainAfterExit", "")
    # The access point's role installs the polkit rule, under its own name.
    assert not os.path.exists("/etc/polkit-1/rules.d/50-aes67.rules")
