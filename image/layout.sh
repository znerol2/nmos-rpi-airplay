# Changes the partitions of a Raspberry Pi OS image in place: the root partition gets room for the
# gateway, and a data partition follows it. The boot partition and the disk identifier stay as
# they are, because the boot command line and fstab name the partitions by that identifier.
#
#   sh image/layout.sh IMAGE
#
# The tools open a partition of the image file by its offset, so this needs no loop device.
# Use it before disk.sh mounts the image.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/disk.sh"
ROOT_PARTITION=2
ROOT_HEADROOM_MIB=1536
DATA_MIB=64
DATA_LABEL=aes67-data
MIB_SECTORS=$((1024 * 1024 / SECTOR_BYTES))

IMAGE=${1:?usage: layout.sh IMAGE}
DATA_SECTORS=$((DATA_MIB * MIB_SECTORS))

plan_partitions() {
  set -- $(partition_sectors "$IMAGE" "$ROOT_PARTITION")
  ROOT_START=$1
  wanted_end=$(($1 + $2 + ROOT_HEADROOM_MIB * MIB_SECTORS))
  # The data partition starts on a whole MiB, a boundary that flash storage likes.
  DATA_START=$(((wanted_end + MIB_SECTORS - 1) / MIB_SECTORS * MIB_SECTORS))
  NEW_ROOT_SECTORS=$((DATA_START - ROOT_START))
}

# The new table is the dump of the old one with a larger root partition and a third line.
new_partition_table() {
  sfdisk -d "$IMAGE" | awk -v size="$NEW_ROOT_SECTORS" -v start="$DATA_START" \
    -v data="$DATA_SECTORS" '
      /start=/ && ++seen == 2 { sub(/size= *[0-9]+/, "size=" size) }
      { print }
      END { print "start=" start ", size=" data ", type=83" }'
}

write_partition_table() {
  truncate -s $(((DATA_START + DATA_SECTORS) * SECTOR_BYTES)) "$IMAGE"
  new_partition_table | sfdisk --quiet --wipe never "$IMAGE"
}

grow_root_filesystem() {
  root="$IMAGE?offset=$((ROOT_START * SECTOR_BYTES))"
  e2fsck -f -p "$root"
  resize2fs "$root" "${NEW_ROOT_SECTORS}s"
}

# The default profile, not the small-file one that mke2fs picks for a filesystem this size, so
# that the partition holds large files with 4 KiB blocks.
make_data_filesystem() {
  mke2fs -q -t ext4 -T default -L "$DATA_LABEL" -E "offset=$((DATA_START * SECTOR_BYTES))" \
    "$IMAGE" "${DATA_SECTORS}s"
}

plan_partitions
write_partition_table
grow_root_filesystem
make_data_filesystem
