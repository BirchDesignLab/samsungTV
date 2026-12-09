#!/bin/sh
# Let one more LAN device use this box's DNS filter (port 53). The firewall
# only answers the Samsung TV by default (install-adguard.sh).
#
#   sudo sh scripts/linux/allow-dns-client.sh 192.168.1.75 "Sony Bravia DNS (watch only)"
#   sudo sh scripts/linux/allow-dns-client.sh --remove 192.168.1.75
#
# Owner runs this (firewall change). Pair it with
# scripts/linux/adguard-watch-client.py if the device should be logged but not filtered.
set -eu
[ "$(id -u)" = 0 ] || { echo "run with sudo" >&2; exit 1; }

if [ "${1:-}" = "--remove" ]; then
    ufw delete allow from "$2" to any port 53 proto udp || true
    ufw delete allow from "$2" to any port 53 proto tcp || true
    exit 0
fi

IP="$1"
NOTE="${2:-DNS filter}"
ufw allow from "$IP" to any port 53 proto udp comment "$NOTE"
ufw allow from "$IP" to any port 53 proto tcp comment "$NOTE"
ufw status | grep -E "^53/"
