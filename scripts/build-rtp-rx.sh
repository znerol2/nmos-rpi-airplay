#!/bin/sh
# Builds the receiver, nmos/rtp_rx/*.c, against the staged PipeWire of a release folder, with the
# headers of the same package version (1.4.2-1+rpt5).
#
#   WORK=<work folder> sh scripts/build-rtp-rx.sh INPUTS RELEASE
#
# INPUTS   the folder with the PipeWire development packages of release/build-inputs.txt.
# RELEASE  the release folder. The build links against RELEASE/root, the stage root with the
#          patched libpipewire, and writes RELEASE/bin/rtp_rx.
set -eu
HERE=$(cd "$(dirname "$0")" && pwd)
DEV=${WORK:?set WORK to the work folder}/pipewire-dev
RELEASE=${2:?usage: build-rtp-rx.sh INPUTS RELEASE}

for deb in "${1:?usage: build-rtp-rx.sh INPUTS RELEASE}"/lib*-dev_1.4.2-1+rpt5_arm64.deb; do
  dpkg-deb -x "$deb" "$DEV"
done
INC=$DEV/usr/include
mkdir -p "$RELEASE/bin"
cc -O2 -Wall -Wextra -DHAVE_PIPEWIRE -I"$INC/pipewire-0.3" -I"$INC/spa-0.2" \
  -o "$RELEASE/bin/rtp_rx" "$HERE"/../nmos/rtp_rx/*.c \
  "$RELEASE/root/usr/lib/aarch64-linux-gnu/libpipewire-0.3.so.0" -lm -lpthread
