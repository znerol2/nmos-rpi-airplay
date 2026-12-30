# Steps that the build scripts share. Source this file; don't run it.

# The upstream sources the builds use, as full commit hashes. A branch or tag can move, so no
# build asks for one.
SHAIRPORT_SYNC_COMMIT=7ce90d89529dd760488f20592a7cbff626672f6c
NQPTP_COMMIT=ab8fb67483411640fd7f1e193889482f2421c37c
NMOS_CPP_COMMIT=b6c83670ba6b37c55b8e4f0b440268016e1b5941
# The raspberrypi/linux commit of the Pi kernel 6.18.65+rpt-rpi-v8, from the changelog of its
# package 1:6.18.65-1+rpt1. The analog driver is built for that kernel only.
KERNEL_COMMIT=5eafcb4f0fe5b158f2c91895d337cbe93bc55cdb
KERNEL_RELEASE=6.18.65+rpt-rpi-v8

fail() {
  echo "ERROR $*" >&2
  exit 1
}

# verify_pinned DIR COMMIT: stops unless DIR is a checkout of exactly COMMIT with no changes.
verify_pinned() {
  actual=$(git -C "$1" rev-parse HEAD) || fail "$1 is not a git checkout"
  if [ "$actual" != "$2" ]; then
    fail "$1 is at $actual, not at $2. Remove $1 to fetch the pinned source."
  fi
  if [ -n "$(git -C "$1" status --porcelain)" ]; then
    fail "$1 has local changes. Remove $1 to start over."
  fi
}

# clone_pinned URL COMMIT DIR: replaces DIR with a fresh checkout of COMMIT.
clone_pinned() {
  rm -rf "$3"
  git clone -q "$1" "$3" || fail "can't clone $1"
  git -C "$3" checkout -q --detach "$2" || fail "$1 has no commit $2"
  verify_pinned "$3" "$2"
}

# apply_patch DIR STRIP PATCH: applies PATCH in DIR, or stops. A hunk that doesn't match
# exactly (fuzz), a rejected hunk and a patch that is already applied all stop the build.
apply_patch() {
  if ! patch -d "$1" -p"$2" -N -F0 --batch --no-backup-if-mismatch <"$3"; then
    fail "$(basename "$3") does not apply cleanly to $1"
  fi
}

# fetch_listed LIST DIR: downloads every file of LIST into DIR and stops unless each matches its
# sha256. Each line of LIST is "SHA256 URL".
fetch_listed() {
  mkdir -p "$2"
  while read -r sum url; do
    file=$2/$(basename "$url")
    curl -fsSL -o "$file" "$url" || fail "can't download $url"
    echo "$sum  $file" | sha256sum -c --quiet - || fail "$url doesn't match its sha256 in $1"
  done <"$1"
}
