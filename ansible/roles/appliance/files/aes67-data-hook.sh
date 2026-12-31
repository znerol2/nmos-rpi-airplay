#!/bin/sh
# Puts the data partition's scripts and the tools that busybox lacks into the initramfs
# (initramfs-tools hook). busybox gives every other command; its mount takes the scripts' options.
PREREQ=""
prereqs() {
  echo "$PREREQ"
}
case $1 in
  prereqs)
    prereqs
    exit 0
    ;;
esac
. /usr/share/initramfs-tools/hook-functions
for tool in e2fsck blkid wipefs; do
  copy_exec "$(command -v "$tool")"
done
for script in aes67-twin-cards.sh aes67-data.sh aes67-data-device.sh; do
  copy_file script "/opt/aes67-gateway/current/scripts/$script" "/scripts/$script"
done
