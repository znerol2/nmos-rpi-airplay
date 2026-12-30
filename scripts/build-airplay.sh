#!/bin/sh
# Builds nqptp and shairport-sync (AirPlay 2) from the pinned sources, with the volume and
# client-name patches on shairport-sync.
#
#   sh scripts/build-airplay.sh BUILD_DIR
#
# Checks out each program afresh into BUILD_DIR/nqptp and BUILD_DIR/shairport-sync and builds it
# there. release/build.sh installs the result into the release. The build needs the packages of
# nmos/build/Dockerfile.
set -eu

HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/build-common.sh"

BUILD_DIR=${1:?usage: build-airplay.sh BUILD_DIR}
VOLUME_PATCH="$HERE/patches/shairport-sync-5.6.3-initial-volume.patch"
NAME_PATCH="$HERE/patches/shairport-sync-5.6.3-client-name.patch"

# AirPlay 2 timing.
build_nqptp() (
  clone_pinned https://github.com/mikebrady/nqptp.git "$NQPTP_COMMIT" "$BUILD_DIR/nqptp"
  cd "$BUILD_DIR/nqptp"
  autoreconf -fi
  ./configure --with-systemd-startup
  make
)

build_shairport_sync() (
  clone_pinned https://github.com/mikebrady/shairport-sync.git "$SHAIRPORT_SYNC_COMMIT" \
    "$BUILD_DIR/shairport-sync"
  apply_patch "$BUILD_DIR/shairport-sync" 1 "$VOLUME_PATCH"
  apply_patch "$BUILD_DIR/shairport-sync" 1 "$NAME_PATCH"
  cd "$BUILD_DIR/shairport-sync"
  autoreconf -fi
  ./configure --sysconfdir=/etc --with-alsa --with-soxr --with-avahi \
    --with-ssl=openssl --with-systemd-startup --with-airplay-2
  make -j2
)

build_nqptp
build_shairport_sync
