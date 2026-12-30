#!/bin/sh
# Starts the AirPlay receiver of the gateway: the release's shairport-sync, playing into the
# gateway's graph. aes67-airplay.service runs it as the gateway's service user. The runner writes
# airplay.env and shairport.conf in /run/aes67-gateway before it reports ready. The environment is
# read here, in the user's own process, so none of the unit's root steps ever sees it.
S=/run/aes67-gateway
set -a
. "$S/airplay.env"
set +a
sh "$(dirname "$0")/aes67-airplay-state.sh" idle
exec "$(dirname "$0")/../bin/shairport-sync" -c "$S/work/gateway/shairport.conf" -vv
