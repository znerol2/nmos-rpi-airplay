#!/bin/sh
# Chooses the source for the analog output of the gateway's graph:
#   aes67-route.sh ap|rx|none|reapply|status
#
# In this graph shairport-sync plays straight into alsa-hw0. Its stream outputs are also
# linked to the sender capture node sender-input, so the sender only ever carries AirPlay.
# The selector works like this:
#   ap    link the shairport-sync stream to alsa-hw0; remove the rtp-rx links into alsa-hw0
#   rx    remove the stream's links to alsa-hw0; link rtp-rx into alsa-hw0
#   none  remove the stream's links to alsa-hw0; remove the rtp-rx links
#
# alsa-hw0 stays the only driver. The script never mutes the stream, because muting silences
# both of its links. The stream keeps its link to the sender, so the network output carries
# AirPlay whatever the analog output plays.
#
# "reapply" repeats the current route and the sender link. The AirPlay session hook calls it,
# so a new AirPlay session is routed at once, and so does the adapter after each receiver
# start, so a new rtp-rx node plays when the route is rx.
#
# After each apply the script reads the links back (see check) and writes what the analog output
# plays to $S/run/route-applied. It writes $S/route, the route last applied with success, only
# when the read-back passes. Otherwise it names each missing or extra link and exits 1. Both files
# live in RAM, under the runtime folder S.
S=${S:-/run/aes67-gateway}
. "$S/aes67-pw-env.sh"
INST=${INST:-gateway-audio}
rx() {
  c=$1
  shift
  PWDEBUG=1 ${RUN:-env -i $(pw_env "$INST")} timeout 10 "$ROOT/usr/bin/$c" "$@" 2>/dev/null
}
node_id() {
  rx pw-cli ls Node | awk -v n="$1" '
    /^[ \t]*id [0-9]+,/ { id = $2; sub(",", "", id) }
    $0 ~ "node.name = \"" n "\"" { print id; exit }'
}
rx_ports() { rx pw-link -o | grep '^rtp-rx:' | sort; }
ap_node() {
  rx pw-link -o | sed -n 's/^\(alsa_playback\.shairport-sync[^:]*\):output_FL$/\1/p' | head -1
}
mute_ap() {
  n=$(ap_node)
  [ -n "$n" ] || return 0
  id=$(node_id "$n")
  [ -n "$id" ] && rx pw-cli s "$id" Props "{ mute: $1 }" >/dev/null
}
# ap_links pw-link-option: links, or with -d unlinks, the stream's outputs to $2 and $3.
ap_links() {
  n=$(ap_node)
  [ -n "$n" ] || return 0
  rx pw-link $1 "$n:output_FL" "$2" >/dev/null
  rx pw-link $1 "$n:output_FR" "$3" >/dev/null
}
link_sender() { ap_links "" sender-input:input_FL sender-input:input_FR; }
link_ap() { ap_links "" alsa-hw0:playback_FL alsa-hw0:playback_FR; }
unlink_ap() { ap_links -d alsa-hw0:playback_FL alsa-hw0:playback_FR; }
unlink_rx() {
  for p in $(rx_ports); do
    for d in alsa-hw0:playback_FL alsa-hw0:playback_FR; do
      rx pw-link -d "$p" "$d"
    done
  done
}
link_rx() {
  L=$(rx_ports | sed -n 1p)
  R=$(rx_ports | sed -n 2p)
  [ -n "$L" ] && [ -n "$R" ] || return 0
  rx pw-link "$L" alsa-hw0:playback_FL
  rx pw-link "$R" alsa-hw0:playback_FR
}
# The stream stays unmuted because it also feeds the sender.
apply() {
  mute_ap false
  link_sender
  case $1 in
    ap)
      link_ap
      unlink_rx
      ;;
    rx)
      unlink_ap
      link_rx
      ;;
    none)
      unlink_ap
      unlink_rx
      ;;
  esac
}
# Links are "output input" pairs joined by ";". stereo NODE PREFIX: the links from the node's two
# outputs into the input ports PREFIX_FL and PREFIX_FR.
stereo() { echo "$1:output_FL ${2}_FL;$1:output_FR ${2}_FR"; }
# The links into the analog output that route $1 makes. Empty when its input has no stream.
route_links() {
  case $1 in
    ap) [ -z "$AP" ] || stereo "$AP" alsa-hw0:playback ;;
    rx) [ -z "$RXR" ] || echo "$RXL alsa-hw0:playback_FL;$RXR alsa-hw0:playback_FR" ;;
  esac
}
sender_links() { [ -z "$AP" ] || stereo "$AP" sender-input:input; }
# Prints each wanted link ($1) that the live links lack, and each live link into the analog
# output that isn't wanted.
link_errors() {
  printf '%s\n' "$LINKS" | awk -v want="$1" '
    BEGIN { n = split(want, w, ";"); for (i = 1; i <= n; i++) if (w[i] != "") need[w[i]] = 1 }
    NF == 2 { seen[$0] = 1 }
    NF == 2 && $2 ~ /^alsa-hw0:/ && !($0 in need) { print "extra link " $1 " -> " $2 }
    END { for (l in need) if (!(l in seen)) { sub(" ", " -> ", l); print "missing link " l } }'
}
# What the analog output plays according to the live links: ap, rx, none or mixed.
shown_route() {
  for r in none ap rx; do
    [ -n "$(link_errors "$(route_links $r)")" ] || {
      echo "$r"
      return
    }
  done
  echo mixed
}
# Reads the links back once and records what the analog output plays. Route $1 is applied when
# its input feeds both analog channels in order, nothing else feeds them, and the AirPlay stream
# feeds the sender. An input without a stream counts as linked, because the hook and the adapter
# apply the route again when its stream starts. pw-link -l prints each port at the start of a
# line, followed by its links as "  |-> port" (outgoing) or "  |<- port" (incoming).
check() {
  AP=$(ap_node)
  RXL=$(rx_ports | sed -n 1p)
  RXR=$(rx_ports | sed -n 2p)
  # When PipeWire doesn't answer, every list is empty and nothing would look wrong.
  if ! listing=$(rx pw-link -l); then
    record_applied unknown
    echo "route $1 is not applied: can't read the links" >&2
    return 1
  fi
  LINKS=$(echo "$listing" | awk '/^[^ \t]/ { port = $1 } $1 == "|->" { print port, $2 }')
  errors=$(link_errors "$(route_links "$1");$(sender_links)")
  if [ -z "$errors" ]; then
    record_applied "$1"
    return 0
  fi
  record_applied "$(shown_route)"
  echo "route $1 is not applied: $errors" >&2
  return 1
}
# The adapter and the session hook both run this script. A rename replaces the file whole.
record_applied() {
  echo "$1" >"$S/run/route-applied.$$"
  mv -f "$S/run/route-applied.$$" "$S/run/route-applied"
}
desired() { cat "$S/route" 2>/dev/null || echo ap; }
applied() { cat "$S/run/route-applied" 2>/dev/null || echo unknown; }
case $1 in
  ap | rx | none)
    apply "$1"
    check "$1" || exit 1
    echo "$1" >"$S/route"
    echo "route=$1 at $(date -Is)"
    ;;
  reapply)
    r=$(desired)
    apply "$r"
    check "$r"
    ;;
  status) echo "route=$(desired) applied=$(applied)" ;;
  *)
    echo "usage: $0 ap|rx|none|reapply|status"
    exit 2
    ;;
esac
