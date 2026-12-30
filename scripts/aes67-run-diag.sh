# Takes a snapshot, in the logs folder, of everything that could explain an underrun. On the
# appliance that folder is in the root's 64 MiB of RAM, so only the newest snapshots stay, and each
# log tail is capped: five snapshots take a few MiB at most.
DIAG_KEEP=5
DIAG_FILE_MAX=262144

diag_hardware() {
  for f in hw_params status sw_params; do cat /proc/asound/card0/pcm0p/sub0/$f; done
  vcgencmd get_throttled
  for c in arm core h264 pwm; do vcgencmd measure_clock $c; done
  vcgencmd measure_volts core
  vcgencmd measure_temp
  cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_cur_freq
  cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor
  cat /proc/loadavg
  free -m
}

diag_interrupts() {
  cat /proc/interrupts
  sleep 3
  echo ===== 3 s later
  cat /proc/interrupts
}

# diag_tail LINES FILE: the file's last lines, and no more than its byte cap.
diag_tail() {
  tail -n "$1" "$2" 2>/dev/null | tail -c "$DIAG_FILE_MAX"
}

# diag_logs DIR: the tails of the gateway's own logs.
diag_logs() {
  diag_tail 3000 "$W/pw.log" >"$1/pw-tail.log"
  diag_tail 60 "$W/samples.txt" >"$1/samples.txt"
  for f in node.log events.txt hook.log adapter.log; do
    diag_tail 500 "$W/$f" >"$1/$f"
  done
  grep -v -E 'do_negotiate|Prop:|Choice:|Id [0-9]+ ' "$W/pw.log" 2>/dev/null |
    tail -n 4000 | tail -c "$DIAG_FILE_MAX" >"$1/pw-filtered.log"
}

# Removes all but the newest snapshots, to leave room for one more. Their names sort by time.
diag_prune() {
  ls -1d "$LOGS"/diag/*/ 2>/dev/null | sort -r | tail -n +"$DIAG_KEEP" | xargs -r rm -rf
}

diag_processes() {
  top -b -n 1 -H | head -40 >"$1/top.txt" 2>&1
  ps -eLo pid,tid,cls,rtprio,ni,psr,stat,pcpu,comm --sort=-pcpu 2>/dev/null |
    head -50 >"$1/threads.txt"
  PWDEBUG=1 pw timeout 8 "$ROOT/usr/bin/pw-top" -b -n 2 >"$1/pw-top.txt" 2>&1
}

diag() {
  diag_prune
  D=$LOGS/diag/$(date +%Y%m%d-%H%M%S)
  mkdir -p "$D"
  {
    echo "== $(date -Is)"
    diag_hardware
  } >"$D/state.txt" 2>&1
  diag_interrupts >"$D/interrupts.txt" 2>&1
  cat /proc/softirqs >"$D/softirqs.txt"
  diag_logs "$D"
  diag_processes "$D"
  echo "diagnostic snapshot in $D $(date -Is)" >>"$W/events.txt"
}
