# Reads ptp4l's clock state for the runner, through the read-only socket.

# The settle limit of the clock, the same as the adapter's: 10 samples in a row below it.
SETTLE_NS=150000
# How long the start waits for it. ptp4l's first step after a boot can take over two minutes;
# after a PTP restart, about 40 s.
CLOCK_WAIT_S=300

# GETs go to ptp4l's read-only socket.
pmc_get() {
  "$ROOT/usr/sbin/pmc" -u -b 0 -d "$PTPDOM" -s "$S/ptp/ptp4l.ro.sock" -i "$S/ptp/pmc.sock" "$@" 2>&1
}

check_clock_writers() {
  for writer in chronyd phc2sys systemd-timesyn; do
    if pgrep -x $writer >/dev/null; then
      fail "$writer runs: ptp4l must be the only process that sets the clock"
    fi
  done
}

# Waits until the offset to the grandmaster stays below SETTLE_NS for 10 samples in a row (one per
# second), for at most CLOCK_WAIT_S. A stable clock passes after 10 s.
wait_for_clock() {
  check_clock_writers
  ok=0
  i=0
  while [ $ok -lt 10 ] && [ $i -lt "$CLOCK_WAIT_S" ]; do
    [ ! -e "$S/ABORT" ] || exit 4
    o=$(pmc_get "GET PORT_DATA_SET" "GET TIME_STATUS_NP")
    st=$(echo "$o" | sed -n 's/.*portState *//p' | head -n 1)
    off=$(echo "$o" | sed -n 's/.*master_offset *//p' | head -n 1)
    if [ "$st" = SLAVE ] && [ -n "$off" ] && [ "${off#-}" -lt "$SETTLE_NS" ]; then
      ok=$((ok + 1))
    else
      ok=0
    fi
    sleep 1
    i=$((i + 1))
  done
  [ $ok -ge 10 ] ||
    fail "PTP offset did not settle below $SETTLE_NS ns in $CLOCK_WAIT_S s (state=$st offset=$off)"
  echo "ptp settled after ${i}s (last offset $off) at $(date -Is)" >>"$W/events.txt"
}

# Every 30 s, until the runner stops: the port state, the grandmaster and the offset.
start_clock_log() {
  (while [ ! -e "$W/stop" ]; do
    echo "== $(date +%T)"
    pmc_get "GET PORT_DATA_SET" "GET PARENT_DATA_SET" "GET TIME_STATUS_NP" |
      grep -E "portState|gmIdentity|grandmasterIdentity|master_offset|gmPresent|timed out|rror"
    sleep 30
  done >"$W/pmc.txt") &
}
