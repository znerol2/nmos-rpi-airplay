#!/bin/sh
# Decides whether aes67-apply.service has work, and keeps the record of its last good run.
#
#   aes67-apply-stamp.sh needed   exit 0 when what the apply reads has changed, 1 when not
#   aes67-apply-stamp.sh begin    remove the stamp, and write the hash of what the apply reads now,
#                                 at the start of a run
#   aes67-apply-stamp.sh finish   make that hash the stamp, once the run's changes are on disk
#
# The hash comes from the page's settings, whether the page has a password, the board's serial,
# the "reset" file and the release in use. A run that fails, or that a power cut stops, leaves no
# stamp, so the next boot applies again, also when the settings are back to those of the last good
# run: the failed run may have changed half of the files. The hash taken at the start is the one
# that counts: a change during the run makes the next run necessary. The page's user may swap its
# file for a link, a pipe or a huge file, so the apply's own copy helper reads it, with the same
# checks; a file it refuses counts as "refused", and the apply then fails on it too.
set -eu
PAGE=${AES67_PAGE:-/var/lib/aes67-setup}
SERIAL=${AES67_SERIAL:-/proc/device-tree/serial-number}
RESET=${AES67_RESET:-/boot/firmware/reset}
RELEASE=${AES67_RELEASE:-/opt/aes67-gateway/current}
RUN=${AES67_APPLY_RUN:-/run/aes67-apply}
STATE=${AES67_APPLY_STATE:-/var/lib/aes67-apply}
COPY=$(dirname "$0")/../ansible/roles/appliance/files/copy-page-settings.py

read_hash() {
  {
    echo settings
    timeout 5 python3 -IB "$COPY" "$PAGE/settings.json" - 2>/dev/null || echo refused
    echo password
    [ ! -e "$PAGE/password" ] || echo set
    echo serial
    cat "$SERIAL" 2>/dev/null || true
    echo reset
    [ ! -e "$RESET" ] || echo present
    echo release
    readlink "$RELEASE" 2>/dev/null || true
  } | sha256sum | cut -d' ' -f1
}

case ${1:-} in
  needed) [ "$(cat "$STATE/stamp" 2>/dev/null || true)" != "$(read_hash)" ] ;;
  begin)
    rm -f "$STATE/stamp"
    read_hash >"$RUN/hash"
    ;;
  finish)
    sync
    cp "$RUN/hash" "$STATE/stamp.new"
    sync "$STATE/stamp.new"
    mv "$STATE/stamp.new" "$STATE/stamp"
    ;;
  *)
    echo "usage: aes67-apply-stamp.sh needed|begin|finish" >&2
    exit 2
    ;;
esac
