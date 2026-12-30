#!/bin/sh
# Traffic priority for the AES67 stream on one network interface: htb on the way out, a policer
# on the way in.
#   class 1:10  real time: PTP (UDP 319, 320), RTP (UDP 5004), IGMP, ARP. First, no limit.
#   class 1:20  app control: AirPlay (TCP 7000, UDP 6000 to 6015), mDNS 5353, NMOS 3215 and 3216,
#               DHCP 67 and 68. Second, no limit.
#   class 1:30  everything else, IPv6 included (ssh, scp, apt): OTHER_MBIT at most, last.
# A port matches as the source or the destination port, so requests and replies both count.
# Why: bulk transfers on the interface that carries the stream caused receiver underruns, sink
# xruns and a tenfold rise of the PTP offset in load tests.
# Usage: aes67-qos.sh start IFACE [LINK_MBIT] [OTHER_MBIT] | stop IFACE | status IFACE
#   LINK_MBIT defaults to 90, under the 100 Mbit/s of the Pi 3 Ethernet and the 1 Gbit/s of the
#   Pi 4 Ethernet, so that the queue forms here and not in the adapter. OTHER_MBIT defaults to 8.
#   Needs CAP_NET_ADMIN only: the kernel loads the tc modules itself.
ACT=$1
IF=$2
LINK=${3:-90}
OTHER=${4:-8}
RT_UDP="319 320 5004"
APP_UDP="5353 67 68"
APP_TCP="7000 3215 3216"
AIRPLAY_UDP=6000 # with the mask 0xfff0: ports 6000 to 6015

usage() {
  echo "usage: $0 start|stop|status IFACE [LINK_MBIT] [OTHER_MBIT]" >&2
  exit 2
}

# PARENT PRIO PROTO PORT MASK ACTION...: one u32 filter for each direction of the port
port_filter() {
  parent=$1 prio=$2 proto=$3 port=$4 mask=$5
  shift 5
  for dir in dport sport; do
    tc filter add dev "$IF" parent "$parent" protocol ip prio "$prio" u32 \
      match ip protocol "$proto" 0xff match ip "$dir" "$port" "$mask" "$@"
  done
}

# PARENT RT_ACTION APP_ACTION: the known ports; IGMP goes with the real-time ports
known_ports() {
  at=$1 rt=$2 app=$3
  for p in $RT_UDP; do port_filter "$at" 1 17 "$p" 0xffff $rt; done
  for p in $APP_UDP; do port_filter "$at" 1 17 "$p" 0xffff $app; done
  port_filter "$at" 1 17 $AIRPLAY_UDP 0xfff0 $app
  for p in $APP_TCP; do port_filter "$at" 1 6 "$p" 0xffff $app; done
  tc filter add dev "$IF" parent "$at" protocol ip prio 1 u32 match ip protocol 2 0xff $rt
}

htb_class() { # ID RATE PRIO
  tc class add dev "$IF" parent 1:1 classid "$1" htb rate "$2" ceil "${LINK}mbit" prio "$3"
}

egress() {
  tc qdisc add dev "$IF" root handle 1: htb default 30 r2q 1000 || exit 1
  tc class add dev "$IF" parent 1: classid 1:1 htb rate "${LINK}mbit"
  htb_class 1:10 $((LINK * 6 / 10))mbit 0
  htb_class 1:20 $((LINK / 10))mbit 1
  tc class add dev "$IF" parent 1:1 classid 1:30 htb rate "${OTHER}mbit" ceil "${OTHER}mbit" \
    prio 2
  tc qdisc add dev "$IF" parent 1:10 handle 10: pfifo limit 128
  tc qdisc add dev "$IF" parent 1:20 handle 20: fq_codel
  tc qdisc add dev "$IF" parent 1:30 handle 30: fq_codel
  known_ports 1: "flowid 1:10" "flowid 1:20"
  tc filter add dev "$IF" parent 1: protocol arp prio 2 u32 match u32 0 0 flowid 1:10
}

# The known ports pass; the rest is policed. TCP backs off when the policer drops its packets.
ingress() {
  tc qdisc add dev "$IF" handle ffff: ingress || exit 1
  known_ports ffff: "action ok" "action ok"
  police="action police rate ${OTHER}mbit burst 256k conform-exceed drop"
  tc filter add dev "$IF" parent ffff: protocol ip prio 2 u32 match u32 0 0 $police
  tc filter add dev "$IF" parent ffff: protocol ipv6 prio 3 u32 match u32 0 0 $police
}

stop() {
  tc qdisc del dev "$IF" root 2>/dev/null
  tc qdisc del dev "$IF" ingress 2>/dev/null
}

[ -n "$IF" ] || usage
case "$ACT" in
  start)
    stop
    egress
    ingress
    echo "qos on $IF: real time first, app control next, the rest ${OTHER} Mbit/s" \
      "(link ${LINK} Mbit/s)"
    ;;
  stop)
    stop
    echo "qos removed from $IF"
    ;;
  status)
    tc -s class show dev "$IF"
    tc -s filter show dev "$IF" parent ffff: 2>/dev/null | grep -E "police|Sent"
    ;;
  *) usage ;;
esac
