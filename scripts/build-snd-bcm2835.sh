#!/bin/sh
# Builds the patched Raspberry Pi analog audio driver (snd-bcm2835) for the pinned Pi kernel.
#
#   WORK=<work folder> sh scripts/build-snd-bcm2835.sh PATCH INPUTS OUT
#
# PATCH   the driver patch, for example scripts/patches/snd-bcm2835-follow-played-total.patch.
# INPUTS  the folder with the kernel header packages of release/build-inputs.txt.
# OUT     the module goes to OUT/<kernel release>/snd-bcm2835.ko.
#
# The driver sources come from the raspberrypi/linux commit in scripts/build-common.sh and must
# match release/snd-bcm2835-sources.sha256. The header packages unpack into /, so run it as root
# in a build container only.
#
# Why: the stock driver rounds the bytes the firmware played to whole periods, and with a 20 ms
# buffer it runs into underruns. The follow-played-total patch reports the played total itself.
set -eu

HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/build-common.sh"

D=${WORK:?set WORK to the work folder}/snd-bcm2835
AUDIO_FILES="Makefile bcm2835-ctl.c bcm2835-pcm.c bcm2835-vchiq.c bcm2835.c bcm2835.h
  vc_vchi_audioserv_defs.h"
VCHIQ_FILES="vchiq_arm.h vchiq_bus.h vchiq_core.h vchiq_debugfs.h vchiq_cfg.h"

# fetch URL FILE
fetch() {
  curl -fsS "$1" -o "$2" || fail "can't download $1"
}

fetch_sources() {
  raw=https://raw.githubusercontent.com/raspberrypi/linux/$KERNEL_COMMIT
  raw=$raw/drivers/staging/vc04_services
  rm -rf "$D"
  mkdir -p "$D/bcm2835-audio" "$D/include/linux/raspberrypi" "$D/interface/vchiq_arm"
  for f in $AUDIO_FILES; do
    fetch "$raw/bcm2835-audio/$f" "$D/bcm2835-audio/$f"
  done
  fetch "$raw/include/linux/raspberrypi/vchiq.h" "$D/include/linux/raspberrypi/vchiq.h"
  for f in $VCHIQ_FILES; do
    fetch "$raw/interface/vchiq_arm/$f" "$D/interface/vchiq_arm/$f"
  done
  if ! (cd "$D" && sha256sum -c --quiet "$HERE/../release/snd-bcm2835-sources.sha256"); then
    fail "the driver sources don't match release/snd-bcm2835-sources.sha256"
  fi
}

if [ $# -ne 3 ] || [ ! -f "$1" ]; then
  fail "usage: build-snd-bcm2835.sh PATCH INPUTS OUT (PATCH is the patch file)"
fi
fetch_sources
# The patch paths start at drivers/staging/vc04_services/. Strip them to match this tree.
apply_patch "$D" 4 "$1"
for deb in "$2"/linux-*.deb; do
  dpkg-deb -x "$deb" /
done
make -C "/usr/src/linux-headers-$KERNEL_RELEASE" M="$D/bcm2835-audio" CONFIG_SND_BCM2835=m modules
install -D -m 644 "$D/bcm2835-audio/snd-bcm2835.ko" "$3/$KERNEL_RELEASE/snd-bcm2835.ko"
