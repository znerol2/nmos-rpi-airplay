#!/bin/sh
# Builds the gateway release tarball. Run it as root in the build image (nmos/build/Dockerfile),
# with the repository mounted read-only.
#
#   sh release/build.sh OUTPUT_FOLDER
#
# Writes OUTPUT_FOLDER/nmos-rpi-airplay-gateway-<version>-<commit>-arm64.tar.gz and a copy of the
# manifest.json in it. The version comes from the commit's v* tag, or is "local".
#
# The build uses only the committed source: it stops on uncommitted changes and builds from a
# copy of the commit at a fixed path in the work folder. Build paths end up in the binaries, so
# the same commit gives the same bytes. The downloads are pinned in release/*.txt and
# scripts/build-common.sh.
set -eu

REPO=$(cd "$(dirname "$0")/.." && pwd)
. "$REPO/scripts/build-common.sh"
OUT=${1:?usage: release/build.sh OUTPUT_FOLDER}
export WORK=/tmp/release-work
SOURCE=$WORK/source
R=$WORK/release
DRIVER_PATCH=scripts/patches/snd-bcm2835-follow-played-total.patch

repo_git() {
  git -c safe.directory="$REPO" -C "$REPO" "$@"
}

describe_source() {
  if [ -n "$(repo_git status --porcelain --untracked-files=no)" ]; then
    fail "$REPO has uncommitted changes; commit them so the manifest names the source"
  fi
  SOURCE_COMMIT=$(repo_git rev-parse HEAD)
  SOURCE_DATE_EPOCH=$(repo_git log -1 --format=%ct)
  TAG=$(repo_git describe --exact-match --tags --match 'v*' HEAD 2>/dev/null) || TAG=
  VERSION=${TAG#v}
  export SOURCE_COMMIT SOURCE_DATE_EPOCH TAG VERSION=${VERSION:-local}
}

copy_sources() {
  mkdir -p "$SOURCE" "$R/scripts" "$R/nmos"
  repo_git archive HEAD | tar -x -C "$SOURCE"
  # Only the files the board runs: the build scripts stay out.
  find "$SOURCE/scripts" -maxdepth 1 -type f \( -name 'aes67-*' -o -name 'aes67_*' \) \
    -exec cp {} "$R/scripts/" \;
  find "$SOURCE/nmos" -maxdepth 1 -name '*.py' ! -name 'mock_*' -exec cp {} "$R/nmos/" \;
  cp -R "$SOURCE/release/wpconf" "$R/wpconf"
  # Root runs the playbooks and the setup page's checker on a board, so the one manifest covers
  # them.
  cp -R "$SOURCE/ansible" "$SOURCE/setup" "$SOURCE/status" "$R/"
}

stage_root() {
  fetch_listed "$SOURCE/release/stage-debs.txt" "$WORK/debs"
  for deb in "$WORK"/debs/*.deb; do
    dpkg-deb -x "$deb" "$R/root"
  done
  # The ALSA configuration links of pipewire-alsa point into the board's /usr/share. The runner
  # writes its own ALSA configuration, and the release keeps no link out of itself.
  find "$R/root" -lname '/*' -delete
  # WIREPLUMBER_CONFIG_DIR replaces the search path, so the stock configuration goes with it.
  cp "$R/root/usr/share/wireplumber/wireplumber.conf" "$R/wpconf/"
  sh "$SOURCE/scripts/patches/build-libpipewire-patched.sh" "$WORK/inputs" "$R/root"
}

build_node() {
  sh "$SOURCE/nmos/build/build-nmoscpp-container.sh" || fail "nmos-cpp didn't build"
  NATIVE=1 REPO="$SOURCE" OUT="$WORK/node" NMOS_INSTALL="$WORK/aes67-nmos/install" \
    sh "$SOURCE/nmos/build/rebuild-node.sh"
  cp "$WORK/node/build/aes67-nmos" "$R/bin/aes67-nmos"
}

# The runner starts the node with LD_LIBRARY_PATH=lib. lib holds the node's libraries that
# Raspberry Pi OS Lite doesn't have, and bundled.txt names their packages for the manifest.
bundle_node_libraries() {
  mkdir -p "$R/lib"
  for library in $(ldd "$R/bin/aes67-nmos" | awk '/libcpprest|libboost_|libdns_sd/ {print $3}'); do
    cp -L "$library" "$R/lib/"
    package=$(dpkg -S "$(readlink -f "$library")" | cut -d: -f1)
    dpkg-query -W -f '${Package} ${Version}\n' "$package"
  done >"$WORK/bundled.txt"
}

build_airplay() {
  sh "$SOURCE/scripts/build-airplay.sh" "$WORK/airplay"
  cp "$WORK/airplay/nqptp/nqptp" "$WORK/airplay/shairport-sync/shairport-sync" "$R/bin/"
}

# The two AirPlay programs link against the build image's libraries. The board gets them from its
# own packages, so airplay-packages.txt names the package of each library that the programs link
# against directly (readelf), and apt installs what those need. A library that no package owns
# stops the build. The loop reads a file, because a failure inside a pipeline would go unnoticed.
list_airplay_packages() {
  for program in nqptp shairport-sync; do
    readelf -d "$R/bin/$program" >>"$WORK/airplay-needed.txt"
    ldd "$R/bin/$program" >>"$WORK/airplay-ldd.txt"
  done
  awk 'NR == FNR { gsub(/[][]/, "", $5); needed[$5] = 1; next } $1 in needed { print $3 }' \
    "$WORK/airplay-needed.txt" "$WORK/airplay-ldd.txt" | sort -u >"$WORK/airplay-libraries.txt"
  : >"$R/airplay-packages.txt"
  while read -r library; do
    package=$(dpkg -S "$(readlink -f "$library")") || fail "no package owns $library"
    echo "${package%%:*}" >>"$R/airplay-packages.txt"
  done <"$WORK/airplay-libraries.txt"
  sort -u -o "$R/airplay-packages.txt" "$R/airplay-packages.txt"
}

write_manifest() {
  export NMOS_CPP_COMMIT NQPTP_COMMIT SHAIRPORT_SYNC_COMMIT KERNEL_COMMIT KERNEL_RELEASE
  export BUNDLED_PACKAGES=$WORK/bundled.txt
  PATCHES="$(cd "$SOURCE" && echo scripts/patches/pipewire-*.patch) $DRIVER_PATCH" python3 -IB \
    "$SOURCE/release/manifest.py" "$R"
}

describe_source
rm -rf "$WORK"
mkdir -p "$R/bin" "$OUT"
copy_sources
fetch_listed "$SOURCE/release/build-inputs.txt" "$WORK/inputs"
stage_root
sh "$SOURCE/scripts/build-rtp-rx.sh" "$WORK/inputs" "$R"
cc -O2 -Wall -o "$R/bin/aes67-sender" "$SOURCE"/sender/*.c -lpthread -lm
build_node
bundle_node_libraries
build_airplay
list_airplay_packages
sh "$SOURCE/scripts/build-snd-bcm2835.sh" "$SOURCE/$DRIVER_PATCH" "$WORK/inputs" "$R/modules"
write_manifest
cp "$R/manifest.json" "$OUT/manifest.json"
sh "$SOURCE/release/pack.sh" "$R" "$OUT"
