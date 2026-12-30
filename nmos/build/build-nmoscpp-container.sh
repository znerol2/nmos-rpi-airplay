#!/bin/sh
# Build the pinned nmos-cpp inside the build image (nmos/build/Dockerfile), which has the packages
# it needs. Output: $WORK/aes67-nmos/install
#
#   WORK=<folder mounted in the container> sh build-nmoscpp-container.sh
#
# WORK  the working folder inside the container. The build writes <WORK>/aes67-nmos. Required.
#
# The script sources scripts/build-common.sh, so mount the whole repository, not only this folder.
# A source folder from an earlier build is used only if it is the pinned revision and has no local
# changes. Otherwise the build stops. Remove <WORK>/aes67-nmos/src to fetch it again.
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
. "$HERE/../../scripts/build-common.sh"
[ -n "${WORK:-}" ] || {
  echo "set WORK to the working folder inside the container" >&2
  exit 2
}
B=$WORK/aes67-nmos

prepare_source() {
  if [ -d "$B/src" ]; then
    verify_pinned "$B/src" "$NMOS_CPP_COMMIT"
  else
    clone_pinned https://github.com/sony/nmos-cpp "$NMOS_CPP_COMMIT" "$B/src"
  fi
}

mkdir -p $B
echo "START $(date -Is)" >$B/status.txt
(prepare_source) || {
  echo "DONE FAIL clone $(date -Is)" >>$B/status.txt
  exit 1
}
cmake -S $B/src/Development -B $B/build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX=$B/install \
  -DNMOS_CPP_BUILD_TESTS=OFF -DNMOS_CPP_BUILD_EXAMPLES=OFF -DNMOS_CPP_USE_SUPPLIED_JSON_SCHEMA_VALIDATOR=ON \
  -DNMOS_CPP_USE_SUPPLIED_JWT_CPP=ON -DNMOS_CPP_USE_AVAHI=ON >$B/configure.log 2>&1 || {
  echo "DONE FAIL configure $(date -Is)" >>$B/status.txt
  exit 1
}
echo "CONFIGURED $(date -Is)" >>$B/status.txt
ninja -C $B/build -j4 >$B/build.log 2>&1 && cmake --install $B/build >>$B/build.log 2>&1 || {
  echo "DONE FAIL build $(date -Is)" >>$B/status.txt
  exit 1
}
mkdir -p $B/install/include/third_party &&
  cp -r $B/src/Development/third_party/nlohmann $B/src/Development/third_party/jwt-cpp \
    $B/install/include/third_party/ || {
  echo "DONE FAIL copy third_party $(date -Is)" >>$B/status.txt
  echo "could not copy the nlohmann and jwt-cpp headers into $B/install" >&2
  exit 1
}
echo "DONE OK $(date -Is)" >>$B/status.txt
