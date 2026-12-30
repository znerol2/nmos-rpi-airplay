#!/bin/sh
# Builds the node (nmos/src) against an installed nmos-cpp in the Debian 13 arm64 build image.
#
#   NMOS_INSTALL=<nmos-cpp install folder> sh nmos/build/rebuild-node.sh
#
# NMOS_INSTALL  the folder that build-nmoscpp-container.sh installed nmos-cpp into (mounted
#               read-only). Required.
# OUT           build folder, default <repo>/tests/.build/node. The binary is OUT/build/aes67-nmos.
# IMAGE         build image, default aes67-nmos-build (see Dockerfile in this folder).
# The repository is mounted read-only, so the build writes nothing outside OUT.
# The docker call mounts the repository at /repo, nmos-cpp at /nmos-install and OUT at
# /scratch/node. The test container uses the same paths, so both modes share one CMake cache
# with one source path and one build path.
#
# Inside a container that already has the build tools, run it with NATIVE=1 to skip the docker call.
set -e
REPO=${REPO:-$(cd "$(dirname "$0")/../.." && pwd)}
OUT=${OUT:-$REPO/tests/.build/node}
IMAGE=${IMAGE:-aes67-nmos-build}
[ -n "$NMOS_INSTALL" ] || {
  echo "set NMOS_INSTALL to the nmos-cpp install folder" >&2
  exit 2
}

if [ -z "$NATIVE" ]; then
  mkdir -p "$OUT"
  exec docker run --rm --platform linux/arm64 \
    -v "$REPO":/repo:ro -v "$NMOS_INSTALL":/nmos-install:ro -v "$OUT":/scratch/node \
    -e NATIVE=1 -e REPO=/repo -e OUT=/scratch/node -e NMOS_INSTALL=/nmos-install \
    "$IMAGE" sh /repo/nmos/build/rebuild-node.sh
fi

mkdir -p "$OUT/build"
cmake -S "$REPO/nmos" -B "$OUT/build" -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -Dnmos-cpp_DIR="$NMOS_INSTALL/lib/cmake/nmos-cpp" >"$OUT/configure.log" 2>&1 || {
  cat "$OUT/configure.log"
  exit 1
}
ninja -C "$OUT/build" -j4 >"$OUT/build.log" 2>&1 || {
  tail -40 "$OUT/build.log"
  exit 1
}
