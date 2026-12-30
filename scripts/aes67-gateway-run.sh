#!/bin/sh
# Runs the gateway: the PipeWire graph, the AES67 sender, the adapter and the NMOS node.
# aes67-gateway.service starts it as the user aes67-gateway inside the network namespace aes67-mv,
# and gives it four folders:
#   RUNTIME_DIRECTORY        /run/aes67-gateway: the working files and the logs, in RAM
#   STATE_DIRECTORY          /var/lib/aes67-gateway: the node's saved state, kept across reboots
#   LOGS_DIRECTORY           /var/log/aes67-gateway: the storm snapshots and their log
#   CONFIGURATION_DIRECTORY  /etc/aes67-gateway: identity.env, settings.json and
#                            sink-defaults.json
# It runs the release it was started from, the folder above its own. It reports ready to systemd
# only when the capture, the sender, the adapter, the Node API and the start-up route work, each
# within a time limit. It exits when a part stops, so that systemd restarts the whole gateway.
# aes67-airplay.service runs the AirPlay receiver next to it, from the files this script writes.
# ptp4l runs in aes67-ptp.service; this script waits until the clock offset is small.
# To stop it: systemctl stop aes67-gateway. To end a run by hand: touch /run/aes67-gateway/ABORT.
R=$(cd "$(dirname "$0")/.." && pwd -P)
S=$RUNTIME_DIRECTORY
STATE=$STATE_DIRECTORY
LOGS=$LOGS_DIRECTORY
INST=gateway-audio
W=$S/work/gateway
STATE_SRC=$S/state/gateway-state.json
STATE_DST=$STATE/gateway-state.json
# aes67-dhcp.service writes the lease in its own runtime folder, next to this one.
LEASE=$(dirname "$S")/aes67-dhcp/lease.env
export S
. "$R/scripts/aes67-pw-env.sh"
for part in base folder clock graph parts airplay-files state diag storm logs watch; do
  . "$R/scripts/aes67-run-$part.sh"
done

# A setting the gateway can't use stops it with exit status 2, which systemd doesn't restart.
load_settings() {
  settings=$(python3 -IB "$R/scripts/aes67-settings.py" gateway "$CONFIGURATION_DIRECTORY" \
    "$W/settings.json" "$STATE_SRC" "$LEASE") || exit 2
  eval "$settings"
}

# The analog mixer has this one writer: the analog output never follows the AirPlay volume.
fix_mixer() {
  if amixer -c0 sset PCM -- 0dB >/dev/null 2>&1; then
    echo "analog mixer PCM fixed at 0 dB $(date -Is)" >>"$W/events.txt"
  fi
}

start_parts() {
  prepare_runtime
  restore_state
  wait_for_clock
  start_clock_log
  start_graph
  start_sender
  start_adapter
  fix_mixer
  write_airplay_files
  # The node starts after the start-up route is set. Its saved route is then applied on top of it.
  route ap
  start_node
}

main() {
  rm -rf "$W"
  mkdir -p "$W"
  # fail tells the journal on this descriptor, and the run log takes the output further down.
  exec 3>&2
  wait_for_lease
  load_settings
  exec >"$W/run.log" 2>&1
  echo start=$(date -Is)
  echo "release $R, sender packet time ${TXPT} us"
  trap 'touch "$W/stop"; echo "mixer end: $(mixer)"; echo finished=$(date -Is)' EXIT
  trap 'exit 0' TERM INT
  echo "mixer before: $(mixer)"
  start_parts
  systemd-notify --ready
  echo "gateway up $(date -Is)" >>"$W/events.txt"
  watch
}

main
