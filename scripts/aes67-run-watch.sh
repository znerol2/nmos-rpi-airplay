# Watches the running gateway until a part stops or the ABORT file appears.

check_parts() {
  for part in graph:$GRAPH_PID wireplumber:$WP_PID sender:$SENDER_PID adapter:$ADAPTER_PID \
    node:$NODE_PID; do
    kill -0 "${part#*:}" 2>/dev/null || fail "${part%%:*} stopped"
  done
  sender_runs || fail "sender stopped"
  capture_ready || fail "capture (pw-cat) stopped"
}

# A gateway that took its address from a lease runs on that address only. A lease that now gives
# another one stops it, and systemd starts it again on the new address. A lease that is lost
# changes nothing: aes67-dhcp-event.sh leaves the file and the address in place.
check_lease() {
  [ "$MODE" = dhcp ] || return 0
  current=$(sed -n 's/^GATEWAY_LAN_IP=//p' "$LEASE" 2>/dev/null)
  [ -z "$current" ] || [ "$current" = "$LANIP" ] || fail "the lease now gives $current, not $LANIP"
}

# Every 5 s: the parts, the saved state, the storm watch and the receiver log. Every 30 s the
# burst check, and once a minute a sample line and the other logs.
watch() {
  tick=0
  while [ ! -e "$S/ABORT" ]; do
    check_parts
    check_lease
    save_state
    watch_storm
    bound_receiver_log
    tick=$((tick + 1))
    [ $((tick % 6)) != 0 ] || watch_bursts
    if [ $((tick % 12)) = 0 ]; then
      write_sample
      bound_logs
    fi
    sleep 5
  done
  echo "stopped by ABORT file $(date -Is)"
}
