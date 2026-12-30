# Finds the data partition from the initramfs: partition 3 of the disk that the root came from,
# with the label aes67-data.
#
#   sh aes67-data-device.sh ROOT_MOUNT FLAG
#
# ROOT_MOUNT is where overlayroot keeps the root partition. Prints the data partition's device.
# Anything it can't prove, such as a root that isn't a partition, no single partition 3 or a
# filesystem with another label, writes the reason to FLAG and exits 1: a guess could check or
# format another disk. A partition 3 that positively holds no filesystem signature, as a
# never-formatted one, still counts: its check then fails and sets the flag, and a reset file can
# format it. The partition table's own tags, such as PARTUUID, don't count as a signature.
set -u
MOUNT=${1:?usage: aes67-data-device.sh ROOT_MOUNT FLAG}
FLAG=${2:?usage: aes67-data-device.sh ROOT_MOUNT FLAG}
MOUNTS=${AES67_MOUNTS:-/proc/mounts}
BLOCK=${AES67_BLOCK:-/sys/class/block}
DEV=${AES67_DEV:-/dev}
NL='
'

fail() {
  echo "aes67-data: $1" >&2
  echo "$1" >"$FLAG"
  exit 1
}

# The kernel name of the one partition mounted at MOUNT, such as mmcblk0p2.
root_partition() {
  source=$(awk -v m="$MOUNT" '$2 == m { n++; s = $1 } END { if (n == 1) print s }' "$MOUNTS")
  name=${source#/dev/}
  [ "$name" != "$source" ] && [ -f "$BLOCK/$name/partition" ] && echo "$name"
}

# The kernel name of the one partition numbered 3 on the disk of partition $1.
third_partition() {
  disk=$(dirname "$(readlink -f "$BLOCK/$1")")
  found=""
  for number in "$disk"/*/partition; do
    [ "$(cat "$number" 2>/dev/null)" = 3 ] && found="$found $(basename "$(dirname "$number")")"
  done
  set -- $found
  [ $# -eq 1 ] && echo "$1"
}

# wipefs lists every signature at every offset it knows, where blkid -p reports at most one and
# can hide one filesystem behind another. blkid -p exits 0 for a filesystem, 2 for none, 8 for
# two that disagree and with other codes for errors. It also exits 2 for a device it can't read,
# so a blank partition needs both tools to agree. Only the filesystem's own LABEL counts.
check_signature() {
  types=$(wipefs --no-act --noheadings --output TYPE "$1") || fail "can't read the signatures of $1"
  tags=$(blkid -p --no-part-details -o export "$1")
  status=$?
  case "$status:$types" in
    2:) return 0 ;;
    0:ext4) ;;
    0:* | 2:* | 8:*) fail "$1 holds another filesystem or more than one: "$types ;;
    *) fail "blkid can't tell what $1 holds (exit $status)" ;;
  esac
  case "$NL$tags$NL" in
    *"${NL}LABEL=aes67-data$NL"*) ;;
    *) fail "$1 isn't labelled aes67-data" ;;
  esac
}

root=$(root_partition) || fail "the root at $MOUNT isn't one partition of a disk"
data=$(third_partition "$root") || fail "the disk of $root has no single partition 3"
[ -b "$DEV/$data" ] || fail "$DEV/$data isn't a block device"
check_signature "$DEV/$data"
echo "$DEV/$data"
