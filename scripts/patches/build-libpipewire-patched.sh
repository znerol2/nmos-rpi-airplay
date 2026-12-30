#!/bin/sh
# Builds the patched PipeWire libraries of the gateway stage in the build image: libpipewire and
# the ALSA plugin of the Raspberry Pi package 1.4.2-1+rpt5. The script unpacks the source fresh
# and applies the patches from scripts/patches/ in this order. The build stops if one does not
# apply cleanly.
#   pipewire-b71b9072  don't update the driver pending state
#   pipewire-2daeb938  remove pending from peers of an inactive node
#   pipewire-cd7280f4  alsa: fix recovery when driver start fails
# A further upstream fix for a prepare failure does not apply to 1.4.2 and is not included.
#
#   WORK=<work folder> sh scripts/patches/build-libpipewire-patched.sh INPUTS ROOT
#
# INPUTS  the folder with the PipeWire source files of release/build-inputs.txt, already checked.
# ROOT    the stage root. The two libraries replace the packaged ones under
#         ROOT/usr/lib/aarch64-linux-gnu.
set -eu

HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/../build-common.sh"

INPUTS=${1:?usage: build-libpipewire-patched.sh INPUTS ROOT}
LIB=${2:?usage: build-libpipewire-patched.sh INPUTS ROOT}/usr/lib/aarch64-linux-gnu
TREE=${WORK:?set WORK to the work folder}/pipewire-1.4.2
LIBRARY=libpipewire-0.3.so.0.1402.0

# release/build-inputs.txt checks the .dsc, and dpkg-source checks the two tarballs against it.
unpack_fresh_tree() {
  rm -rf "$TREE"
  dpkg-source -x "$INPUTS/pipewire_1.4.2-1+rpt5.dsc" "$TREE"
}

# patch_tree ID...: applies the patch of each upstream commit ID.
patch_tree() {
  for id in "$@"; do
    apply_patch "$TREE" 1 "$HERE"/pipewire-"$id"-*.patch
  done
}

# The recovery patch calls update_sources(), which 1.4.2 defines further down in alsa-pcm.c.
# A forward declaration in front of alsa_recover() lets it compile.
declare_update_sources() {
  file=$TREE/spa/plugins/alsa/alsa-pcm.c
  signature='^static int alsa_recover(struct state \*state)$'
  declaration='static void update_sources(struct state *state, bool active);'
  sed -i "/$signature/i $declaration\\n" "$file"
  if [ "$(grep -cxF "$declaration" "$file")" -ne 1 ]; then
    fail "alsa_recover() was not found in $file"
  fi
}

configure_build() {
  rm -rf build
  meson setup build --prefix=/usr -Ddocs=disabled -Dman=disabled \
    -Dexamples=disabled -Dtests=disabled -Dgstreamer=disabled -Dsystemd=disabled \
    -Dpipewire-alsa=disabled -Dpipewire-jack=disabled -Dpipewire-v4l2=disabled \
    -Dsession-managers=[] -Dpw-cat=disabled -Dlibpulse=disabled -Dlibusb=disabled \
    -Dsdl2=disabled -Dsndfile=disabled -Dlibmysofa=disabled -Droc=disabled -Dx11=disabled \
    -Dlv2=disabled -Dopus=disabled -Dreadline=disabled -Dpam-defaults-install=false \
    -Drlimits-install=false -Dlogind=disabled -Davahi=disabled -Draop=disabled \
    -Dflatpak=disabled -Dgsettings=disabled -Dsnap=disabled -Dlibcanberra=disabled \
    -Decho-cancel-webrtc=disabled -Debur128=disabled -Dlibffado=disabled -Davb=disabled \
    -Dcompress-offload=disabled -Dbluez5=disabled -Dlibcamera=disabled -Dv4l2=disabled \
    -Dvulkan=disabled -Djack=disabled -Dffmpeg=disabled -Dpw-cat-ffmpeg=disabled
}

build_libraries() (
  cd "$TREE"
  configure_build
  ninja -C build src/pipewire/$LIBRARY spa/plugins/alsa/libspa-alsa.so
  strip --strip-unneeded -o "$LIB/$LIBRARY" build/src/pipewire/$LIBRARY
  strip --strip-unneeded -o "$LIB/spa-0.2/alsa/libspa-alsa.so" \
    build/spa/plugins/alsa/libspa-alsa.so
)

unpack_fresh_tree
patch_tree b71b9072 2daeb938 cd7280f4
declare_update_sources
build_libraries
