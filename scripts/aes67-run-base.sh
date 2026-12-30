# Holds the helpers that every part of the runner uses. aes67-gateway-run.sh sources it; it sets
# W and INST and keeps the journal on file descriptor 3.

# fail MESSAGE: stops the gateway with exit status 3, which systemd restarts.
fail() {
  echo "ABORT: $*"
  echo "ABORT: $*" >&3
  exit 3
}

# pw CMD...: runs CMD as a client of the graph, with the staged PipeWire.
pw() {
  env -i $(pw_env "$INST") "$@"
}

cause() {
  last=$(tail -n 1 "${CAUSE_LOG:-/dev/null}" 2>/dev/null)
  [ -z "$last" ] || echo ": $last"
}

# wait_for TRIES WHAT CMD...: runs CMD once a second until it succeeds, at most TRIES times.
# When it gives up, it adds the last line of the file named in CAUSE_LOG, if any, to the message.
wait_for() {
  limit=$1
  what=$2
  shift 2
  i=0
  until "$@"; do
    i=$((i + 1))
    [ $i -lt "$limit" ] || fail "$what: not ready after $limit s$(cause)"
    sleep 1
  done
  echo "$what ready after $i s $(date -Is)" >>"$W/events.txt"
}

# answers URL: an HTTP GET of URL succeeds within 2 s.
answers() {
  python3 -IB -c 'import sys, urllib.request as u; u.urlopen(sys.argv[1], timeout=2)' "$1" \
    2>/dev/null
}

# size FILE: the size of FILE in bytes, 0 when it doesn't exist.
size() { stat -c %s "$1" 2>/dev/null || echo 0; }

mixer() { amixer -c0 sget PCM | tail -1; }
