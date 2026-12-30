# Starts the gateway's PipeWire graph, with the analog output as its only driver.

set_quantum() {
  PWDEBUG=1 pw timeout 10 "$ROOT/usr/bin/pw-metadata" -n settings 0 clock.force-quantum "$1" \
    >/dev/null 2>&1
}

graph_set() { sed -i "s/$1 = $2\$/$1 = $3/" "$W/graph.conf"; }

write_graph() {
  cp "$R/scripts/aes67-graph.conf.in" "$W/graph.conf"
  [ "$SINK_TSCHED" = false ] || graph_set api.alsa.disable-tsched true false
  graph_set api.alsa.headroom 0 "$SINK_HEADROOM"
  graph_set api.alsa.period-num 2 "$SINK_PERIODS"
  graph_set api.alsa.period-size 480 "$SINK_PERIOD_SIZE"
}

# The names of the graph's nodes that may drive it.
graph_drivers() {
  pw timeout 10 "$ROOT/usr/bin/pw-dump" 2>/dev/null | python3 -IB -c '
import json, sys
for o in json.load(sys.stdin):
    props = (o.get("info") or {}).get("props") or {}
    if o.get("type") == "PipeWire:Interface:Node" and props.get("node.driver") in (True, "true"):
        print(props.get("node.name"))' 2>/dev/null
}

# The sink settings and the Pi 4 driver patch assume that the analog output drives the graph.
sink_drives() { [ "$(graph_drivers)" = alsa-hw0 ]; }

start_graph() {
  write_graph
  PWDEBUG=3 pw "$ROOT/usr/bin/pipewire" -c "$W/graph.conf" >>"$W/pw.log" 2>&1 &
  GRAPH_PID=$!
  wait_for 10 "graph socket" test -S "$S/run/$INST/$INST"
  PWDEBUG=2 pw "$ROOT/usr/bin/wireplumber" -p gateway >>"$W/wp.log" 2>&1 &
  WP_PID=$!
  sleep 4
  set_quantum "$QUANT" || fail "can't set the graph quantum $QUANT"
  wait_for 10 "alsa-hw0 as the only driver of the graph" sink_drives
}
