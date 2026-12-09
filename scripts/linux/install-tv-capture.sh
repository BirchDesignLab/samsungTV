#!/bin/sh
# systemd unit for tv-capture.py (root: conntrack + tshark). Needs tv-gateway.sh up.
#   sudo sh scripts/linux/install-tv-capture.sh            # install + start
#   sudo sh scripts/linux/install-tv-capture.sh --remove
set -eu
[ "$(id -u)" = 0 ] || { echo "run with sudo" >&2; exit 1; }
UNIT=/etc/systemd/system/tv-capture.service
HERE="$(cd "$(dirname "$0")" && pwd)"
if [ "${1:-}" = "--remove" ]; then
    systemctl disable --now tv-capture.service 2>/dev/null || true
    rm -f "$UNIT"; systemctl daemon-reload; echo removed; exit 0
fi
command -v conntrack >/dev/null && command -v tshark >/dev/null || { echo "apt install conntrack tshark first" >&2; exit 1; }
cat > "$UNIT" <<UNIT
[Unit]
Description=TV flow + server-name log (tv-capture.py)
After=tv-gateway.service
Requires=tv-gateway.service

[Service]
ExecStart=/usr/bin/python3 -u $HERE/tv-capture.py --data /home/thobbs/tv-analytics
Restart=always
RestartSec=10
Nice=10

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now tv-capture.service
sleep 3
systemctl status tv-capture.service --no-pager | head -8
