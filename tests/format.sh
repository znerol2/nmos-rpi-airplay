#!/bin/sh
# Runs tests/format.py in the test image, so everyone gets the same formatter versions.
#   tests/format.sh           rewrite the files that need it
#   tests/format.sh --check   list the files that need it, and exit 1 if there are any
# Exit status 2 means that the image build or a formatter failed.
REPO=$(cd "$(dirname "$0")/.." && pwd)
mount=rw
[ "$1" = --check ] && mount=ro
docker build -q --platform linux/arm64 -t aes67-tests -f "$REPO/tests/Dockerfile" \
  "$REPO/tests" >/dev/null || exit 2
exec docker run --rm --platform linux/arm64 -v "$REPO:/repo:$mount" aes67-tests \
  python3 /repo/tests/format.py "$@"
