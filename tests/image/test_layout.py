"""image/layout.sh on a fake base image: the boot partition stays as it is, the root partition
grows with its filesystem, and a data partition follows it."""

import re

import pytest

from conftest import BOOT_SECTORS, BOOT_START, DISK_ID, ROOT_SECTORS, ROOT_START, SECTOR
from conftest import run, script


def read_partition(image, start, sectors):
    with open(image, "rb") as f:
        f.seek(start * SECTOR)
        return f.read(sectors * SECTOR)


def table(image):
    """The start and size in sectors of each partition, by number."""
    dump = run("sfdisk", "-d", str(image)).stdout
    found = re.findall(r"start=\s*(\d+), size=\s*(\d+)", dump)
    return [(int(start), int(size)) for start, size in found]


def filesystem(image, start):
    """The fields of the superblock of the ext4 filesystem at a sector."""
    result = run("tune2fs", "-l", f"{image}?offset={start * SECTOR}")
    assert result.returncode == 0, result.stderr
    return dict(re.findall(r"^([^:\n]+):\s+(.*)$", result.stdout, re.MULTILINE))


@pytest.fixture
def laid_out(base_image):
    boot = read_partition(base_image, BOOT_START, BOOT_SECTORS)
    disk_id = run("sfdisk", "--disk-id", str(base_image)).stdout.strip()
    result = run("sh", script("layout.sh"), str(base_image))
    assert result.returncode == 0, result.stderr
    return base_image, boot, disk_id


def test_the_boot_partition_and_the_disk_identifier_stay_as_they_were(laid_out):
    image, boot, disk_id = laid_out
    assert read_partition(image, BOOT_START, BOOT_SECTORS) == boot
    assert table(image)[0] == (BOOT_START, BOOT_SECTORS)
    assert run("sfdisk", "--disk-id", str(image)).stdout.strip() == disk_id == DISK_ID


def test_the_root_partition_grows_and_its_filesystem_fills_it(laid_out):
    image, _, _ = laid_out
    start, sectors = table(image)[1]
    assert start == ROOT_START
    assert sectors > ROOT_SECTORS + 1024 * 1024 * 1024 // SECTOR
    fs = filesystem(image, start)
    used = int(fs["Block count"]) * int(fs["Block size"])
    assert sectors * SECTOR - used < int(fs["Block size"])
    checked = run("e2fsck", "-fn", f"{image}?offset={start * SECTOR}")
    assert checked.returncode == 0, checked.stdout


def test_the_root_partition_keeps_its_files(laid_out):
    image, _, _ = laid_out
    offset = table(image)[1][0] * SECTOR
    shown = run("debugfs", "-R", "cat /etc/marker", f"{image}?offset={offset}")
    assert shown.stdout == "root partition\n"


def test_a_data_partition_follows_the_root_partition(laid_out):
    image, _, _ = laid_out
    (_, _), (root_start, root_sectors), (start, sectors) = table(image)
    assert start == root_start + root_sectors
    assert sectors * SECTOR == 64 * 1024 * 1024
    assert image.stat().st_size == (start + sectors) * SECTOR
    fs = filesystem(image, start)
    assert fs["Filesystem volume name"] == "aes67-data"
    assert "extent" in fs["Filesystem features"]
    assert fs["Block size"] == "4096"
