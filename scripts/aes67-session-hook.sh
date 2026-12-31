#!/bin/sh
# Gates and links a new AirPlay stream once, when the session begins.
# shairport-sync runs this as "run_this_before_play_begins". It runs it as the gateway's service
# user, in the host's network namespace, and without a shell, so keep the shebang and the execute
# bit. It reaches the graph through the PipeWire socket in the runtime folder.
# The hook fires before the output is prepared, so the stream and its ports show up later. This
# script waits for both ports (up to 10 s), applies the current route once, and applies it a
# second time 1 s later in case the stream was not ready for the mute. shairport-sync doesn't
# wait for the hook (no wait_for_completion), so a late stream holds up nothing. Output goes to
# hook.log in the work folder.
HERE=$(dirname "$0")
sh "$HERE/aes67-airplay-state.sh" playing
S=/run/aes67-gateway
W=$S/work/gateway
INST=${INST:-gateway-audio}
. "$HERE/aes67-pw-env.sh"
PWDEBUG=1
export PWDEBUG
# Unquoted: pw_env prints NAME=VALUE words with no spaces in them, and export takes each one.
export $(pw_env "$INST")
pwl() { timeout 10 "$ROOT/usr/bin/pw-link" "$@" 2>/dev/null; }
route() { RUN=env S=$S sh "$HERE/aes67-route.sh" reapply; }
# The runner fixes the analogue mixer at 0 dB, and nothing here touches it. shairport-sync applies
# the AirPlay volume in software (shairport.conf has no mixer_control_name), so a new AirPlay
# session cannot change the level of the network stream or of the analogue output.
# Fade-in: the hook sets the new stream's PipeWire volume to 0 as soon as it sees the stream. It
# then raises the volume to 1 in FADE_STEPS steps of 0.2 s (default 10 steps, so 2 s, on a
# squared curve). This is the stream's own volume, on top of the software volume that
# shairport-sync sets from the sender, so the slider is not touched. The fade also shapes the
# AirPlay audio sent to the network. FADE_STEPS=0 turns it off.
FADE_STEPS=${FADE_STEPS:-10}
pwc() { timeout 10 "$ROOT/usr/bin/pw-cli" "$@" 2>/dev/null; }
node_id() {
  pwc ls Node | awk -v n="$1" '
    /^[ \t]*id [0-9]+,/ { id = $2; sub(",", "", id) }
    $0 ~ "node.name = \"" n "\"" { print id; exit }'
}
fade_in() { # $1 = node id
  i=1
  while [ "$i" -le "$FADE_STEPS" ]; do
    level=$(awk -v i="$i" -v n="$FADE_STEPS" 'BEGIN { printf "%.3f", (i / n) * (i / n) }')
    pwc s "$1" Props "{ volume: $level }" >/dev/null
    sleep 0.2
    i=$((i + 1))
  done
  echo "fade-in done $(date -Is)"
}
# The shairport-sync stream node, once both of its output ports exist.
stream_node() {
  out=$(pwl -o)
  n=$(printf '%s\n' "$out" |
    sed -n 's/^\(alsa_playback\.shairport-sync[^:]*\):output_FL$/\1/p' | head -1)
  [ -n "$n" ] && printf '%s\n' "$out" | grep -qxF "$n:output_FR" && echo "$n"
}
start_fade() {
  [ "$FADE_STEPS" -gt 0 ] || return 0
  id=$(node_id "$1")
  [ -n "$id" ] || return 0
  pwc s "$id" Props "{ volume: 0.0 }" >/dev/null
  echo "fade-in start node $id $(date -Is)"
  fade_in "$id" &
}
route_stream() {
  start_fade "$1"
  route
  echo "applied (pass 1) $(date -Is) stream=$1"
  sleep 1
  route
  echo "applied (pass 2) $(date -Is)"
}
main() {
  echo "hook start $(date -Is) route=$(cat "$S/route" 2>/dev/null)"
  end=$(($(date +%s) + 10))
  while [ "$(date +%s)" -lt "$end" ]; do
    if n=$(stream_node); then
      route_stream "$n"
      return 0
    fi
    sleep 0.25
  done
  echo "no stream after 10 s $(date -Is)"
  return 1
}
main >>"$W/hook.log" 2>&1 </dev/null
