# Keeps the gateway's logs in RAM within their size limits, for the watch loop.

# base: the xrun lines of pw.log before its last trim.
base=0

# A sample line once a minute: the xrun total, the firmware's throttle flags, the mixer and the
# free space in the runtime folder.
write_sample() {
  total=$((base + $(grep -c node_xrun "$W/pw.log" 2>/dev/null)))
  free_kb=$(df -k "$S" | awk 'NR==2{print $4}')
  echo "$(date +%T) xruns_total=$total $(vcgencmd get_throttled) $(mixer | tr -s ' ')" \
    "run_free_kb=$free_kb" >>"$W/samples.txt"
}

# A trim of pw.log also resets the storm watch, which counts its XRun lines.
bound_logs() {
  if [ "$(size "$W/pw.log")" -gt 3000000 ]; then
    base=$total
    : >"$W/pw.log"
    last=0
    pc=-1
  fi
  for f in node.log adapter.log rec.log sender.log wp.log pmc.txt events.txt; do
    [ "$(size "$W/$f")" -le 2000000 ] || : >"$W/$f"
  done
  if [ "$(size "$W/samples.txt")" -gt 500000 ]; then
    tail -n 2000 "$W/samples.txt" >"$W/samples.new" && mv "$W/samples.new" "$W/samples.txt"
  fi
}

# The receivers append to rx.log, so emptying it is safe while they run. It grows by about
# 40 MB a day.
bound_receiver_log() {
  [ "$(size "$S/run/rx.log")" -le 4000000 ] || : >"$S/run/rx.log"
}
