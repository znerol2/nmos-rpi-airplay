# Checks that one attached card alone has the disk ID of the root:
#
#   sh aes67-twin-cards.sh FLAG
#
# Every card written from one image has the same ID, and the boot command line and fstab find the
# root and the boot partition by it. With two such cards attached, either may give the root, the
# settings or the "reset" file. FLAG then gets the reason and the script exits 1, and the callers
# mount, format and reset nothing. The initramfs runs this before the data partition mounts, and
# the apply runs it again, because a card in a USB reader may appear late.
set -u
FLAG=${1:?usage: aes67-twin-cards.sh FLAG}
CMDLINE=${AES67_CMDLINE:-/proc/cmdline}
BLOCK=${AES67_BLOCK:-/sys/class/block}

fail() {
  echo "aes67-twin-cards: $2" >&2
  echo "$1: $2" >"$FLAG"
  exit 1
}

# The PARTUUID of the root, such as 1234abcd-02: the disk ID and the partition number.
root=$(awk -v RS='[ \n]+' 'sub(/^root=PARTUUID=/, "") { id = $0 } END { print id }' "$CMDLINE")
[ -n "$root" ] || fail unproven "the command line doesn't name the root by its PARTUUID"

# A second card may lack partitions, so any PARTUUID with the root's disk ID that is there twice
# counts. The kernel lists each partition's PARTUUID in its uevent file, and ignores its case.
uevents=$(cat "$BLOCK"/*/uevent) || fail unproven "can't read every entry of $BLOCK"
printf '%s\n' "$uevents" | awk -F= -v root="$root" '
  BEGIN { disk = root = tolower(root); sub(/-[^-]*$/, "-", disk) }
  $1 == "PARTUUID" && index(tolower($2), disk) == 1 { if (seen[tolower($2)]++) twins = 1 }
  END { exit twins ? 3 : !(root in seen) }'
case $? in
  0) ;;
  3) fail twins "two cards have the disk ID of the root, $root" ;;
  *) fail unproven "no partition has the PARTUUID of the root, $root" ;;
esac
