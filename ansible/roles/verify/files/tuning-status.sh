#!/bin/sh
# Lists each tuning of the gateway with its state on this board: active, not needed on this
# board, or missing. A loaded stock driver where the board needs the patched one counts as
# missing.
#   sh tuning-status.sh stock|patched
show() {
  if [ "$2" = no ]; then
    echo "$1: not needed on this board"
  elif [ "$3" = yes ]; then
    echo "$1: active"
  else
    echo "$1: missing"
  fi
}

# answer CMD...: yes when CMD succeeds, no otherwise.
answer() {
  if "$@" >/dev/null 2>&1; then echo yes; else echo no; fi
}

running() { answer systemctl is-active --quiet "$1"; }

# The sysfs root, which the tests point at a fake tree.
SYSFS=${AES67_SYSFS:-/sys}

# Whether an interface runs on the Pi 3's USB Ethernet chip. The module folder alone proves
# nothing: every board's kernel has the smsc95xx driver built in.
smsc95xx_bound() {
  for driver in "$SYSFS"/class/net/*/device/driver; do
    case $(readlink "$driver") in */smsc95xx) return 0 ;; esac
  done
  return 1
}

patched_loaded() {
  loaded=$(cat /sys/module/snd_bcm2835/srcversion 2>/dev/null)
  patched=$(modinfo -F srcversion "/lib/modules/$(uname -r)/updates/snd-bcm2835.ko" 2>/dev/null)
  [ -n "$loaded" ] && [ "$loaded" = "$patched" ]
}

show "USB interrupt pinning" "$(answer grep -q dwc_otg /proc/interrupts)" \
  "$(running aes67-irq-cpus.service)"
show "VCHIQ thread priority" "$(answer test -e /dev/vchiq)" "$(running aes67-vchiq-prio.service)"
show "CPU performance governor" yes \
  "$(answer grep -qx performance /sys/devices/system/cpu/cpu0/cpufreq/scaling_governor)"
show "Ethernet receive batching off" "$(answer smsc95xx_bound)" \
  "$(answer grep -qx N "$SYSFS/module/smsc95xx/parameters/turbo_mode")"
show "kworker priority" yes "$(running aes67-kworker-prio.service)"
show "stream port traffic priority" yes "$(running aes67-qos@eth0.service)"
show "patched analog driver" "$(answer test "$1" = patched)" "$(answer patched_loaded)"
