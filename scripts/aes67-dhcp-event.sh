#!/bin/sh
# Applies a DHCP lease to the gateway's interface. udhcpc runs it, inside the namespace, with the
# event name as its argument and the lease in its environment (interface, ip, mask, router).
# aes67-dhcp.service starts udhcpc. The address and the default route go on the interface, and
# lease.env in the unit's runtime folder tells the gateway what they are: the address, the router
# and the subnet's prefix length, which decides whether the router is on the link. The script
# writes a new file and renames it, so a reader never sees half of one. The lease's address is the
# interface's only global one (the namespace's placeholder is link scope), so a lease with another
# address removes the old one first and the interface never holds two. It has no label:
# getifaddrs would name it by the label, and the node finds its address by the interface's name.
# A lease that is lost is logged and left alone: the address stays until the next lease replaces
# it, so a short outage of the DHCP server doesn't stop the gateway.
set -e

# Removes the global addresses other than the one the lease gives. A new address is added after
# this: in one subnet the new one would be a secondary of the old one, and deleting the old one
# would delete it too.
drop_old_addresses() {
  for old in $(ip -4 -o addr show dev "$interface" scope global | awk '{print $4}'); do
    [ "$old" = "$ip/$mask" ] || ip addr del "$old" dev "$interface"
  done
}

apply() {
  gw=${router%% *}
  drop_old_addresses
  ip addr replace "$ip/$mask" dev "$interface"
  ip route replace default via "$gw" dev "$interface"
  new=$(mktemp "$RUNTIME_DIRECTORY/lease.XXXXXX")
  printf 'GATEWAY_LAN_IP=%s\nGATEWAY_GW=%s\nGATEWAY_PREFIX=%s\n' "$ip" "$gw" "$mask" >"$new"
  chmod 644 "$new"
  mv "$new" "$RUNTIME_DIRECTORY/lease.env"
}

case "$1" in
  bound | renew) apply ;;
  leasefail | nak) echo "DHCP $1 on $interface: keeping the address in use" >&2 ;;
esac
