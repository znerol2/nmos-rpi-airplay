# Mounts the data partition in a new root and gives each owner its folder, from the initramfs:
#
#   sh aes67-data.sh ROOT DEVICE FLAG
#
# ROOT is the root that overlayroot made, whose writes land in RAM. DEVICE is the data partition,
# which keeps the files that must survive a reboot. The folders bind over the paths that their
# services already use. A partition that e2fsck can't check or repair safely, or that doesn't
# mount, gets no bind: the services then write to RAM, and FLAG holds the reason, for the settings
# page and the apply. A failure after the mount takes every bind and the mount away again first.
# The flag's first word says what failed. A reset may format a partition whose flag says
# "unusable:", for a filesystem that fails its check, or "unmountable:", for one that passes it but
# doesn't mount, which counts as broken: the next boot probably can't read it either. A reset
# keeps the partition for "unchecked:", when e2fsck itself failed, and for "unbound:", a step
# before or after the mount: either may still hold the settings and the SSH host key.
set -u
ROOT=${1:?usage: aes67-data.sh ROOT DEVICE FLAG}
DEVICE=${2:?usage: aes67-data.sh ROOT DEVICE FLAG}
FLAG=${3:?usage: aes67-data.sh ROOT DEVICE FLAG}
DATA=/var/lib/aes67-data
# Each folder, its owner, its mode and the path it binds over. ssh/ has no bind: sshd reads its
# key there.
FOLDERS="setup:aes67-setup:0700:/var/lib/aes67-setup
gateway:aes67-gateway:0755:/var/lib/aes67-gateway
timesync:root:0755:/var/lib/systemd/timesync ssh:root:0700:"
BOUND=""

# fail KIND REASON
fail() {
  echo "aes67-data: $2" >&2
  echo "$1: $2" >"$FLAG"
  exit 1
}

# Nothing of the partition stays in the root, so no service writes half to it and half to RAM,
# and nothing holds the partition when the apply formats it.
unwind() {
  for target in $BOUND; do
    umount "$target"
  done
  umount "$ROOT$DATA"
  fail unbound "$1"
}

# e2fsck -p exits with a sum of bits. 1 means it repaired the filesystem, and 2 that it asks for
# a reboot, which only a mounted filesystem needs: a second check confirms that this one is clean.
# Only 4, errors left uncorrected, proves damage, and the partition then stays as it is, for the
# owner's reset to format. 8 and up mean that e2fsck failed or didn't run, as does a status that
# still asks for a reboot.
check_filesystem() {
  e2fsck -p "$DEVICE"
  status=$?
  if [ $status -lt 4 ] && [ $((status & 2)) -ne 0 ]; then
    e2fsck -p "$DEVICE"
    status=$?
  fi
  case $status in
    0 | 1) ;;
    4 | 5 | 6 | 7) fail unusable "e2fsck can't repair $DEVICE safely" ;;
    *) check_failed ;;
  esac
}

# e2fsck can't open a partition with no filesystem, which the search lets through as never
# formatted. Any other partition may be healthy, so a reset doesn't format it.
check_failed() {
  types=$(wipefs --no-act --noheadings --output TYPE "$DEVICE") && [ -z "$types" ] &&
    fail unusable "$DEVICE holds no filesystem"
  fail unchecked "e2fsck didn't check $DEVICE: exit $status"
}

# The numeric uid:gid of a user of the new root: the initramfs has no user database of its own.
ids_of() {
  awk -F: -v user="$1" '$1 == user { print $3 ":" $4 }' "$ROOT/etc/passwd"
}

# The entry is checked without following a link: a link on the partition could point root's
# chown or a bind anywhere. Owner and mode are set and read back before any bind.
prepare_folder() {
  folder=$ROOT$DATA/$1
  if [ -L "$folder" ] || { [ -e "$folder" ] && [ ! -d "$folder" ]; }; then
    unwind "$folder isn't a folder"
  fi
  [ -d "$folder" ] || mkdir "$folder" || unwind "can't make $folder"
  ids=$(ids_of "$2")
  [ -n "$ids" ] || unwind "the root has no user $2"
  chown "$ids" "$folder" && chmod "$3" "$folder" || unwind "can't set the owner of $folder"
  [ "$(stat -c '%F %u:%g %a' "$folder")" = "directory $ids ${3#0}" ] ||
    unwind "$folder doesn't belong to $2 with mode $3"
}

bind_folder() {
  [ -n "$2" ] || return 0
  mkdir -p "$ROOT$2" && mount --bind "$ROOT$DATA/$1" "$ROOT$2" || unwind "can't bind $2"
  BOUND="$ROOT$2 $BOUND"
}

check_filesystem
mkdir -p "$ROOT$DATA" || fail unbound "can't make $ROOT$DATA"
mount -t ext4 -o rw,noatime,nodev,nosuid,noexec "$DEVICE" "$ROOT$DATA" ||
  fail unmountable "can't mount $DEVICE"
for entry in $FOLDERS; do
  IFS=: read -r name owner mode target <<EOF
$entry
EOF
  prepare_folder "$name" "$owner" "$mode"
  bind_folder "$name" "$target"
done
