#!/bin/sh
# Records in $S the AirPlay sender's state, name and volume. The settings page's status writer
# reads the files. shairport-sync's hooks run this script, and shairport-sync exports the
# sender's name to the play hooks as SPS_CLIENT_NAME.
#   aes67-airplay-state.sh playing|idle   writes airplay-state; idle also removes airplay-volume
#   aes67-airplay-state.sh volume DB      writes airplay-volume, DB from 0 to -30, -144 muted
set -eu
S=${S:-/run/aes67-gateway}
usage='usage: aes67-airplay-state.sh playing|idle|volume DB'
action=${1:?$usage}

# Writes beside the file and moves it, so a reader never sees half a file.
write_file() {
  tmp=$(mktemp "$S/$1.XXXXXX")
  printf '%s\n' "$2" >"$tmp"
  chmod 0644 "$tmp"
  mv "$tmp" "$S/$1"
}

case "$action" in
  playing | idle)
    name=
    if [ "$action" = playing ]; then
      name=$(printf '%s' "${SPS_CLIENT_NAME:-}" | tr -d '[:cntrl:]' | head -c 64)
    else
      rm -f "$S/airplay-volume"
    fi
    write_file airplay-state "state=$action
name=$name"
    ;;
  volume)
    value=${2:?$usage}
    # A decimal number: an optional minus, digits, an optional fraction.
    case "$value" in
      '' | *[!0-9.-]* | *-*-* | *.*.* | *[0-9]-* | . | - | -.* | .* | *.)
        echo "not a number: $value" >&2
        exit 2
        ;;
    esac
    write_file airplay-volume "volume_db=$value"
    ;;
  *)
    echo "$usage" >&2
    exit 2
    ;;
esac
