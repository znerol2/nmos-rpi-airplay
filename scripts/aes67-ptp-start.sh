#!/bin/sh
# Starts ptp4l for aes67-ptp.service on the PTP domain of the setting aes67_ptp_domain, which
# scripts/aes67-settings.py checks. The domain on the command line replaces domainNumber in
# aes67-ptp4l.conf.
HERE=$(dirname "$0")
domain=$(python3 -IB "$HERE/aes67-settings.py" ptp-domain /etc/aes67-gateway) || exit 2
exec "$HERE/../root/usr/sbin/ptp4l" -i ptpmv0 -m -f "$HERE/aes67-ptp4l.conf" \
  --domainNumber "$domain"
