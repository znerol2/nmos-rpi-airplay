#!/bin/sh
# Gives the VCHIQ kernel threads a real-time priority.
# The analog output (bcm2835 audio) works through the VideoCore firmware. The interrupt
# "irq/3-VCHIQ doorbell" wakes the kernel thread vchiq-slot/0, which wakes the PipeWire data
# loop. These threads boot in the normal scheduling class (nice -19 or -20), so real-time threads
# such as the sender (aes67-sender, FIFO 10) or the shairport-sync player (FIFO 3) can
# starve them and delay the data loop. This is a priority inversion.
# Runs at boot from aes67-vchiq-prio.service, as a dynamic user with CAP_SYS_NICE.
# Usage: aes67-vchiq-prio.sh [PRIORITY]   (default 90; "off" restores the normal class)
P=${1:-90}
# the driver may start after this service
i=0
while [ -z "$(pgrep 'vchiq-(slot|recy|sync)/0')" ] && [ $i -lt 30 ]; do
  sleep 2
  i=$((i + 1))
done
for t in $(pgrep 'vchiq-(slot|recy|sync)/0'); do
  if [ "$P" = off ]; then
    chrt -o -p 0 "$t" && echo "pid $t -> normal class"
  else chrt -f -p "$P" "$t" && echo "pid $t -> FIFO $P"; fi
done
