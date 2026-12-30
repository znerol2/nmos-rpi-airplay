# Mounts a disk image's boot and root partitions as one folder, so a command can work in it.
# Source this file; don't run it.
#
#   . image/disk.sh
#   run_in_image IMAGE ROOT COMMAND [ARGUMENT...]
#
# Needs root and loop devices, so it runs in a privileged container. Partition devices don't
# appear in a container, so each partition gets a loop device with an offset. Whatever the command
# does, run_in_image unmounts everything and detaches the loop devices it attached, and no others.
# The loop devices belong to the whole machine, and other builds may be using theirs.
SECTOR_BYTES=512
LOOP_MAJOR=7
ATTACHED=""
MOUNTED=""

# partition_sectors IMAGE NUMBER: prints the first sector and the size of a partition.
partition_sectors() {
  sfdisk -d "$1" | awk -v n="$2" '/start=/ && ++seen == n { gsub(/[=,]/, " "); print $4, $6 }'
}

# attach_partition NUMBER: sets LOOP to a new loop device for a partition of the image. A
# privileged container's /dev is fixed when it starts, so the node of a new device may be missing.
attach_partition() {
  set -- $(partition_sectors "$IMAGE" "$1")
  LOOP=$(losetup --find)
  # A device without a node is printed as "/dev/loopN (lost)".
  LOOP=${LOOP%% *}
  [ -b "$LOOP" ] || mknod "$LOOP" b "$LOOP_MAJOR" "${LOOP#/dev/loop}"
  losetup --offset $(($1 * SECTOR_BYTES)) --sizelimit $(($2 * SECTOR_BYTES)) "$LOOP" "$IMAGE"
  ATTACHED="$LOOP $ATTACHED"
}

mount_partition() {
  attach_partition "$1"
  mount "$LOOP" "$2"
  MOUNTED="$2 $MOUNTED"
}

mount_image() {
  mkdir -p "$ROOT"
  mount_partition 2 "$ROOT"
  mount_partition 1 "$ROOT/boot/firmware"
  for folder in proc sys dev; do
    mount --bind "/$folder" "$ROOT/$folder"
    MOUNTED="$ROOT/$folder $MOUNTED"
  done
  # Without this, installing a package starts its daemon, which keeps the mounts busy.
  printf '#!/bin/sh\nexit 101\n' >"$ROOT/usr/sbin/policy-rc.d"
  chmod 755 "$ROOT/usr/sbin/policy-rc.d"
}

# unmount_image: undoes mount_image, newest mount first. An error doesn't stop it, so one stuck
# mount doesn't leave the other loop devices attached.
unmount_image() {
  rm -f "$ROOT/usr/sbin/policy-rc.d"
  for mount_point in $MOUNTED; do
    umount "$mount_point" || echo "ERROR can't unmount $mount_point" >&2
  done
  for device in $ATTACHED; do
    losetup --detach "$device" || echo "ERROR can't detach $device" >&2
  done
  MOUNTED=""
  ATTACHED=""
}

# run_in_image: runs the command with the image mounted. Callers run with set -e: a failing step
# stops the shell with its status, and the EXIT trap unmounts and detaches everything. Don't call
# it in a condition or after ||, because that turns set -e off for the whole command.
run_in_image() {
  IMAGE=$1
  ROOT=$2
  shift 2
  trap unmount_image EXIT
  trap 'exit 1' HUP INT TERM
  mount_image
  "$@"
  unmount_image
  trap - EXIT HUP INT TERM
}
