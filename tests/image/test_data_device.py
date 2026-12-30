"""scripts/aes67-data-device.sh, which finds the data partition in the initramfs: partition 3 of the
root's own disk, labelled aes67-data, or one that positively holds no filesystem signature. The
disks have a real partition table, so blkid always sees a PARTUUID. Anything it can't prove, an
unclear probe included, leaves the flag and names no partition. It runs with only the initramfs's
commands, from busybox or from the host. Runs in the privileged container."""

import subprocess

import pytest

from conftest import run
from data_disks import Disks


@pytest.fixture(params=["busybox", "host"])
def disks(tmp_path, request):
    disks = Disks(tmp_path, request.param)
    yield disks
    disks.detach()


def named(disks, result, name):
    return (result.returncode, result.stdout, disks.flag()) == (0, f"{disks.node(name)}\n", None)


def refused(result, disks):
    return result.returncode == 1 and result.stdout == "" and bool(disks.flag())


def test_a_blank_third_partition_is_named_although_it_has_a_partuuid(disks):
    _, root, data = disks.disk()
    assert "PARTUUID=" in run("blkid", disks.node(data)).stdout
    assert named(disks, disks.find(root), data)


def test_the_third_partition_with_its_label_is_named(disks):
    _, root, data = disks.disk()
    disks.ext4(data, "aes67-data")
    assert named(disks, disks.find(root), data)


def test_a_filesystem_with_another_label_is_refused(disks):
    _, root, data = disks.disk()
    disks.ext4(data, "aes67-data-old")
    assert refused(disks.find(root), disks)
    assert "isn't labelled aes67-data" in disks.flag()


def vfat_boot_sector(disks, data):
    image = disks.base / "vfat.img"
    subprocess.run(["mkfs.vfat", "-C", str(image), "1024"], check=True, capture_output=True)
    with open(image, "rb") as source, open(disks.node(data), "r+b") as target:
        target.write(source.read(512))


def iso9660_descriptor(disks, data):
    with open(disks.node(data), "r+b") as target:
        target.seek(32768)
        target.write(b"\x01CD001\x01")


@pytest.mark.parametrize("second", [vfat_boot_sector, iso9660_descriptor])
def test_two_filesystem_signatures_on_one_partition_are_refused(disks, second):
    _, root, data = disks.disk()
    disks.ext4(data, "aes67-data")
    second(disks, data)
    assert refused(disks.find(root), disks)


@pytest.mark.parametrize("tool, status", [("blkid", 8), ("blkid", 4), ("wipefs", 1)])
def test_a_probe_that_is_ambivalent_or_fails_is_refused(disks, tool, status):
    _, root, _ = disks.disk()
    disks.shim(tool, status)
    assert refused(disks.find(root), disks)


def test_a_root_on_another_disk_takes_that_disks_partition_or_none(disks):
    _, root, data = disks.disk()
    disks.ext4(data, "aes67-data")
    _, other_root = disks.disk(partitions=2)
    assert refused(disks.find(other_root), disks)
    assert "no single partition 3" in disks.flag()
    (disks.base / "flag").unlink()
    assert named(disks, disks.find(root), data)


@pytest.mark.parametrize("fault", ["no partition 3", "two roots", "no root", "whole disk"])
def test_a_root_it_cant_prove_leaves_the_flag_and_names_no_partition(disks, fault):
    names = disks.disk(partitions=2 if fault == "no partition 3" else 3)
    disks.ext4(names[-1], "aes67-data")
    whole = names[0].removesuffix("p1")
    mounted = {"two roots": names[:2], "no root": [], "whole disk": [whole]}.get(fault, names[1:2])
    assert refused(disks.find(*mounted), disks)
