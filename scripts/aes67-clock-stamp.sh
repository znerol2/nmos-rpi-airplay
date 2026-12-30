#!/bin/sh
# Succeeds only while PTP is locked. aes67-clock-stamp.timer starts aes67-clock-stamp.service,
# which runs this check as ptp4l's user and then touches the systemd clock stamp file, so that
# systemd (PID 1) sets the clock to at least that time at the next boot. The boards have no RTC
# and no fake-hwclock. A stale boot clock fails the check, so it never moves the stamp back.
D=/run/aes67-ptp
HERE=$(dirname "$0")
PMC=$HERE/../root/usr/sbin/pmc
domain=$(python3 -IB "$HERE/aes67-settings.py" ptp-domain /etc/aes67-gateway) || exit 1
out=$("$PMC" -u -b 0 -d "$domain" -s "$D/ptp4l.ro.sock" -i "$D/pmc-stamp.sock" \
  "GET PORT_DATA_SET" "GET TIME_STATUS_NP" 2>/dev/null)
st=$(echo "$out" | sed -n 's/.*portState *//p' | head -n 1)
off=$(echo "$out" | sed -n 's/.*master_offset *//p' | head -n 1)
[ "$st" = SLAVE ] && [ -n "$off" ] && [ "${off#-}" -lt 1000000 ] || {
  echo "PTP not locked (state=$st offset=$off): stamp not touched"
  exit 1
}
echo "PTP locked (offset $off ns): stamping"
