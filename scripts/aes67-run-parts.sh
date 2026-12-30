# Starts the processes around the graph, each with its readiness check. They are the sender,
# the adapter, the start-up route and the NMOS node.

capture_ready() {
  pw timeout 10 "$ROOT/usr/bin/pw-link" -i 2>/dev/null | grep -qx "sender-input:input_FL"
}

# The sender itself, found by its control socket. SENDER_PID is the shell around the pipe from
# pw-cat, which lives as long as pw-cat does.
sender_runs() { pgrep -f "[-]-control $S/run/sender.ctl" >/dev/null; }

# The send loop runs at SCHED_FIFO 10 at every packet time: under the normal class it woke up to
# 9 ms late at 1 ms. So does pw-cat, which feeds it: pw-cat processes audio in its main thread,
# and without it the capture underran about every 3 minutes next to a FIFO 10 sender. The unit's
# LimitRTPRIO allows both.
start_sender() {
  PWDEBUG=1 pw sh -c "chrt -f 10 pw-cat --record --raw --target 0 -P node.name=sender-input \
    --rate 48000 --channels 2 --format s24 - 2>>'$W/rec.log' | '$R/bin/aes67-sender' \
    --stop-file '$W/stop' --no-sap --idle --bind $LANIP --group $GROUP \
    --control '$S/run/sender.ctl' --ptime-us $TXPT --fifo 10 2>>'$W/sender.log'" &
  SENDER_PID=$!
  # pw-cat writes why it can't start, such as a library it can't load, to rec.log.
  CAUSE_LOG="$W/rec.log"
  wait_for 10 "capture (pw-cat)" capture_ready
  unset CAUSE_LOG
  wait_for 10 "sender control socket" test -S "$S/run/sender.ctl"
}

start_adapter() {
  RUN="env -i $(pw_env "$INST")" python3 -IB "$R/nmos/adapter.py" --iface-ip "$LANIP" \
    --group "$GROUP" --stage "$S" --ctl-sock "$S/run/sender.ctl" --rx-latency-ms "$RXLAT" \
    --rx-engine "$RXENG" --tx-ptime-us "$TXPT" --src-mac "$MVMAC" --name "$GATEWAY_NAME" \
    --quantum "$QUANT" --clock-mode "$CLOCKMODE" --domain "$PTPDOM" --pw-user "$(id -un)" \
    >>"$W/adapter.log" 2>&1 &
  ADAPTER_PID=$!
  wait_for 20 adapter answers http://127.0.0.1:8090/api/v1/status
}

route() {
  RUN="env -i $(pw_env "$INST")" sh "$R/scripts/aes67-route.sh" "$1" \
    >>"$W/events.txt" 2>&1 || fail "route $1 failed, see events.txt"
}

# The node checks its own settings at start and exits with status 1 on one it can't use. Any other
# error at its start gives status 1 too, and stops the gateway for good with this message.
node_stopped() {
  wait "$NODE_PID"
  status=$?
  [ "$status" = 1 ] || fail "the node exited with status $status, see node.log"
  echo "ABORT: the node refused a setting, see node.log" >&3
  exit 2
}

node_ready() {
  kill -0 "$NODE_PID" 2>/dev/null || node_stopped
  answers "http://127.0.0.1:$NODE_PORT/x-nmos/node/v1.3/self"
}

start_node() {
  env -i LD_LIBRARY_PATH="$R/lib" "$R/bin/aes67-nmos" "$W/settings.json" >>"$W/node.log" 2>&1 &
  NODE_PID=$!
  wait_for 30 "Node API" node_ready
}
