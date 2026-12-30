#!/bin/sh
# Pins the dwc_otg (USB host) interrupt threads to the housekeeping cores 0 and 1.
# With threadirqs these threads are ordinary tasks. The hardware interrupt itself cannot be moved
# (irq 51 and 74 reject smp_affinity).
# Runs at boot from aes67-irq-cpus.service, as a dynamic user with CAP_SYS_NICE.
# Usage: aes67-irq-cpus.sh [CPULIST]   (default 0,1; use 0-3 to undo)
CPUS=${1:-0,1}
# wait for the threads
i=0
while [ -z "$(ps -eLo comm | grep -E '^irq/[0-9]+-dwc_otg')" ] && [ $i -lt 30 ]; do
  sleep 2
  i=$((i + 1))
done
for t in $(ps -eLo tid,comm | awk '/irq\/[0-9]+-dwc_otg/ {print $1}'); do
  taskset -p -c "$CPUS" "$t" >/dev/null && echo "tid $t -> cpus $CPUS"
done
