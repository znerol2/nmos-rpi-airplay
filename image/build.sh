#!/bin/sh
# Builds the gateway's appliance image from a release tarball, on any computer with Docker. Its
# containers are arm64, which Docker emulates on an x86 computer, more slowly. It does its work in
# a privileged container, because mounting a disk image needs loop devices.
#
#   sh image/build.sh RELEASE_TARBALL [OUTPUT_FOLDER]
#
# RELEASE_TARBALL is the output of release/build.sh. Writes OUTPUT_FOLDER/
# nmos-rpi-airplay-<version>-<commit>-arm64.img.xz and a SHA256SUMS file next to it. The folder
# defaults to tests/.build/image.
#
# The work happens in a Docker volume that this script creates and removes, not in a bind mount of
# your folders: a loop device over a mounted folder of the Docker machine is slow or fails, and df
# on a bind mount measures the wrong disk. The download of the base image, pinned in
# image/base.txt, is kept in tests/.build/image-cache and checked by its sha256 each time.
set -eu

REPO=$(cd "$(dirname "$0")/.." && pwd)
. "$REPO/scripts/build-common.sh"
. "$REPO/image/disk.sh"
BUILD_IMAGE=aes67-image-build
# The base image unpacks to about 3 GB; the install, the copy for compression and the result need
# the rest.
MIN_FREE_MB=$((7 * 1024))
WORK=/work
CACHE=/cache
OUT=/out

# image_name RELEASE: nmos-rpi-airplay-gateway-<version>-<commit>-arm64.tar.gz becomes
# nmos-rpi-airplay-<version>-<commit>-arm64.img.xz.
image_name() {
  case $(basename "$1") in
    nmos-rpi-airplay-gateway-*-arm64.tar.gz) ;;
    *) fail "$1 isn't a release tarball of release/build.sh" ;;
  esac
  basename "$1" .tar.gz | sed -e 's/-gateway-/-/' -e 's/$/.img.xz/'
}

fetch_base() {
  read -r sum url <"$REPO/image/base.txt"
  BASE=$CACHE/$(basename "$url")
  if ! echo "$sum  $BASE" | sha256sum -c --quiet - 2>/dev/null; then
    fetch_listed "$REPO/image/base.txt" "$CACHE"
  fi
}

install_and_check() {
  sh "$REPO/image/chroot.sh" "$ROOT" "$1"
  python3 -I "$REPO/image/check-rootfs.py" "$ROOT"
  python3 -I "$REPO/image/check-appliance.py" "$ROOT"
  sh "$REPO/image/boot-check.sh" "$ROOT"
}

write_output() {
  xz -T0 -c "$WORK/image.img" >"$OUT/$1"
  (cd "$OUT" && sha256sum "$1" >SHA256SUMS)
}

build_in_container() {
  name=$(image_name "$1")
  fetch_base
  xz -dc "$BASE" >"$WORK/image.img"
  sh "$REPO/image/layout.sh" "$WORK/image.img"
  run_in_image "$WORK/image.img" "$WORK/root" install_and_check "$1"
  write_output "$name"
}

# stop_unless_space VOLUME: stops before any work when the Docker machine's disk is nearly full.
stop_unless_space() {
  free_mb=$(docker run --rm -v "$1:$WORK" "$BUILD_IMAGE" df -Pm "$WORK" |
    awk 'NR == 2 { print $4 }')
  if [ "$free_mb" -lt "$MIN_FREE_MB" ]; then
    fail "the Docker machine has $free_mb MB free, the build needs $MIN_FREE_MB"
  fi
}

build_with_docker() {
  release=$(cd "$(dirname "$1")" && pwd)/$(basename "$1")
  [ -f "$release" ] || fail "$1 doesn't exist"
  mkdir -p "$2" "$REPO/tests/.build/image-cache"
  docker build -q --platform linux/arm64 -t "$BUILD_IMAGE" -f "$REPO/image/Dockerfile" \
    "$REPO/image" >/dev/null
  volume=aes67-image-work-$$
  docker volume create "$volume" >/dev/null
  trap 'docker volume rm "$volume" >/dev/null' EXIT
  stop_unless_space "$volume"
  docker run --rm --init --privileged --platform linux/arm64 -e AES67_IMAGE_INSIDE=1 \
    -v "$REPO:/repo:ro" -v "$volume:$WORK" -v "$REPO/tests/.build/image-cache:$CACHE" \
    -v "$(cd "$2" && pwd):$OUT" -v "$(dirname "$release"):/release:ro" \
    "$BUILD_IMAGE" sh /repo/image/build.sh "/release/$(basename "$release")"
}

if [ -n "${AES67_IMAGE_INSIDE:-}" ]; then
  build_in_container "${1:?usage: build.sh RELEASE_TARBALL}"
else
  build_with_docker "${1:?usage: build.sh RELEASE_TARBALL [OUTPUT_FOLDER]}" \
    "${2:-$REPO/tests/.build/image}"
fi
