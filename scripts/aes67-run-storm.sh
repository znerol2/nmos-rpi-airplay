# Ends xrun storms on the analog output. A sink reset comes first, a gateway restart last.
#
# After a sink restart, the analogue output (bcm2835, firmware driver) can take about 29 ms to
# deliver its first wake-up. That is longer than the 20 ms buffer, so the sink restarts again and
# again, at about 33 xruns a second. Changing the graph quantum ends a storm; a restart costs about
# 3 minutes of silence.

# pc: the last xrun count, -1 right after pw.log was trimmed. rt0 and rn: the start and the
# number of sink resets in the current two minutes. last and bad: the XRun lines at the last
# burst check, and the bursts in a row.
pc=0
rt0=0
rn=0
last=0
bad=0

storm_restart() {
  echo "xrun storm: $1, restarting the gateway $(date -Is)" >>"$LOGS/storm-restarts.log"
  diag
  fail "xrun storm on alsa-hw0: $1"
}

# The xrun count of the sink's last XRun line in pw.log.
xrun_count() {
  c=$(grep node_xrun "$W/pw.log" 2>/dev/null | tail -n 1 | sed -n 's/.*count:\([0-9]*\).*/\1/p')
  c=${c:-0}
}

# A jump of 40 xruns since the last look resets the sink. After three resets in two minutes,
# the gateway restarts.
watch_storm() {
  xrun_count
  # After a trim of pw.log, the first count logged is a new baseline, not a jump.
  if [ "$pc" -lt 0 ]; then [ "$c" -gt 0 ] && pc=$c; elif [ "$c" -lt "$pc" ]; then pc=$c; fi
  if [ "$pc" -ge 0 ] && [ $((c - pc)) -ge 40 ]; then
    now=$(date +%s)
    if [ $((now - rt0)) -gt 120 ]; then
      rt0=$now
      rn=0
    fi
    rn=$((rn + 1))
    [ $rn -le 3 ] || storm_restart "sink resets did not hold"
    echo "sink reset: xrun storm, count $c, $(date -Is)" >>"$W/events.txt"
    set_quantum $((QUANT + 32))
    sleep 2
    set_quantum "$QUANT"
    xrun_count
  fi
  [ "$pc" -lt 0 ] || pc=$c
}

# Every 30 s. PipeWire logs at most one XRun line per 2 s, so a storm shows as about 15 lines in
# 30 s. Normal is 0 to 2. Two bursts in a row restart the gateway.
watch_bursts() {
  n=$(grep -c node_xrun "$W/pw.log" 2>/dev/null)
  [ "$n" -ge "$last" ] || last=0
  if [ $((n - last)) -ge 8 ]; then
    bad=$((bad + 1))
    echo "xrun burst: $((n - last)) log lines in 30 s ($bad of 2) $(date -Is)" >>"$W/events.txt"
  else
    bad=0
  fi
  last=$n
  # On the first burst, take the snapshot while the storm runs.
  if [ $bad -ge 1 ] && [ ! -e "$W/diag-taken" ]; then
    diag
    touch "$W/diag-taken"
  fi
  [ $bad -lt 2 ] || storm_restart "bursts for a minute"
}
