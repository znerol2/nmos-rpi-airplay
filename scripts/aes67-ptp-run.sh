#!/bin/sh
# Creates and removes the network namespace that PTP and the gateway run in. aes67-netns.service
# runs it as root, the gateway's only long-lived setup that needs root:
#   aes67-ptp-run.sh up     the namespace aes67-mv with the macvlan ptpmv0 on eth0, which carries
#                           the gateway's MAC from identity.env, and its LAN address and routes
#                           (with DHCP, aes67-dhcp.service adds the address and the router)
#   aes67-ptp-run.sh down   delete the namespace and the macvlan
# ptp4l (aes67-ptp.service) and the gateway (aes67-gateway.service) run inside the namespace as
# their own users. The namespace stays while ptp4l restarts, so the gateway always stops before
# the namespace goes.
NS=aes67-mv
IF=ptpmv0
HERE=$(dirname "$0")

down() {
  ip netns del $NS 2>/dev/null || true
  ip link del $IF 2>/dev/null || true
}

wait_for_eth0() {
  i=0
  while [ "$(cat /sys/class/net/eth0/operstate 2>/dev/null)" != up ] && [ $i -lt 60 ]; do
    sleep 1
    i=$((i + 1))
  done
  [ "$(cat /sys/class/net/eth0/operstate 2>/dev/null)" = up ] || {
    echo "eth0 is not up after 60 s" >&2
    exit 1
  }
}

add_lan_address() {
  ip -n $NS addr add "$LANIP/24" dev $IF
  ip -n $NS route add default via "$GW" dev $IF
}

up() (
  set -e
  identity=$(python3 -IB "$HERE/aes67-settings.py" identity /etc/aes67-gateway)
  eval "$identity"
  wait_for_eth0
  down
  ip netns add $NS
  ip link add link eth0 name $IF address "$MVMAC" type macvlan mode bridge
  ip link set $IF netns $NS
  ip -n $NS link set lo up
  ip -n $NS link set $IF up
  ip -n $NS addr add 169.254.77.1/16 dev $IF scope link
  ip -n $NS route add 224.0.0.0/4 dev $IF
  if [ "$MODE" = static ]; then
    add_lan_address
  fi
  ip netns exec $NS sysctl -q -w net.ipv4.conf.$IF.rp_filter=0 net.ipv4.conf.all.rp_filter=0
)

case "$1" in
  up) up ;;
  down) down ;;
  *)
    echo "usage: $0 up|down" >&2
    exit 2
    ;;
esac
