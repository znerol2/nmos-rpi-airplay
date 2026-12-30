#!/bin/sh
# Packs a release folder into a tarball whose digest depends only on the files' content and modes.
#
#   SOURCE_DATE_EPOCH=<commit time> VERSION=<version> SOURCE_COMMIT=<commit> \
#     sh release/pack.sh RELEASE_FOLDER OUTPUT_FOLDER
#
# Writes OUTPUT_FOLDER/nmos-rpi-airplay-gateway-<version>-<commit>-arm64.tar.gz, with the first 12
# hex digits of the commit, and prints its path. Every entry gets the commit time, owner and group
# 0, and the read and execute bits of its owner, without write access for group and others. The
# names are sorted, and gzip stores no name or time.
set -eu
: "${SOURCE_DATE_EPOCH:?set SOURCE_DATE_EPOCH to the commit time}"
short=$(echo "${SOURCE_COMMIT:?set SOURCE_COMMIT}" | cut -c 1-12)
tarball=$2/nmos-rpi-airplay-gateway-${VERSION:?set VERSION}-$short-arm64.tar.gz
tar -C "$1" -c -f "$tarball" -I "gzip -9 -n" --format=gnu --sort=name \
  --mtime="@$SOURCE_DATE_EPOCH" --owner=0 --group=0 --numeric-owner --mode=u+rw,go=u,go-w .
echo "$tarball"
