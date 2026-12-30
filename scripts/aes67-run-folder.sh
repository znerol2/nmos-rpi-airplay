# Prepares the runtime folder S that the adapter and the route script work in, for the runner.
# device.yml reads which release, identity and settings the gateway runs from it.

# A gateway that takes its address from DHCP waits for aes67-dhcp.service to write the lease.
wait_for_lease() {
  grep -qx GATEWAY_LAN_IP=dhcp "$CONFIGURATION_DIRECTORY/identity.env" || return 0
  wait_for 120 "DHCP lease" test -s "$LEASE"
}

# The adapter and the route script find the release through links in the runtime folder.
prepare_runtime() {
  mkdir -p "$S/run/$INST" "$S/home" "$S/state" "$S/ptp"
  chmod 700 "$S/run/$INST"
  ln -sfn "$R/root" "$S/root"
  ln -sfn "$R/wpconf" "$S/wpconf"
  ln -sfn "$R/bin/rtp_rx" "$S/rtp_rx"
  ln -sfn "$R/scripts/aes67-pw-env.sh" "$S/aes67-pw-env.sh"
  ln -sfn "$R/scripts/aes67-route.sh" "$S/aes67-route.sh"
  # pmc's client sockets. ptp4l answers into them, so the folder and every socket pmc creates in
  # it belong to ptp4l's group.
  chgrp aes67-ptp "$S/ptp" || fail "can't give $S/ptp to the group aes67-ptp"
  chmod 2750 "$S/ptp"
  ln -sfn /run/aes67-ptp/ptp4l.ro.sock "$S/ptp/ptp4l.ro.sock"
  echo "$R" >"$S/release"
  cp "$CONFIGURATION_DIRECTORY/identity.env" "$S/identity.env" || fail "can't read identity.env"
  cp "$CONFIGURATION_DIRECTORY/settings.json" "$S/settings.json" || fail "can't read settings.json"
  free_kb=$(df -k "$S" | awk 'NR==2{print $4}')
  [ "$free_kb" -ge 50000 ] || fail "less than 50 MB free in $S"
}
