# Keeps the node's saved state across restarts. The node writes STATE_SRC in RAM; STATE_DST is its
# copy in the state folder.

restore_state() {
  [ ! -s "$STATE_DST" ] || cp "$STATE_DST" "$STATE_SRC" || fail "can't restore $STATE_DST"
}

# Copies the node's saved state to the state folder when it changed. The copy reaches the disk
# before the rename, and the rename before the next check, so a power cut leaves the old file or
# the new one. A copy that fails stops the gateway.
save_state() {
  if [ ! -s "$STATE_SRC" ] || cmp -s "$STATE_SRC" "$STATE_DST"; then
    return 0
  fi
  cp "$STATE_SRC" "$STATE_DST.tmp" || fail "can't save the state to $STATE_DST.tmp"
  sync "$STATE_DST.tmp" || fail "can't sync $STATE_DST.tmp"
  mv "$STATE_DST.tmp" "$STATE_DST" || fail "can't rename the state to $STATE_DST"
  sync "$STATE" || fail "can't sync $STATE"
  echo "state saved $(date -Is)" >>"$W/events.txt"
}
