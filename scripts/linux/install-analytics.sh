#!/usr/bin/env bash
# Nightly TV DNS archive on the Linux machine (systemd user timer).
# Pulls AdGuard's query log (127.0.0.1:3000) and merges it into
# ~/tv-analytics/YYYY-MM.ndjson so nothing ages out past AdGuard's 90 days.
# The archive is private and lives outside the repo. After each pull it
# rebuilds the publishable dataset: ~/tv-analytics/public/<device>.json
# (devices listed in ~/tv-analytics/devices.json).
#   bash scripts/linux/install-analytics.sh
set -euo pipefail
repo="$(cd "$(dirname "$0")/../.." && pwd)"
unit="$HOME/.config/systemd/user"
mkdir -p "$unit" "$HOME/tv-analytics"

cat > "$unit/tv-analytics.service" <<EOF
[Unit]
Description=Archive the TVs' DNS query log (AdGuard Home)

[Service]
Type=oneshot
ExecStart=/usr/bin/python3 $repo/scripts/analytics/pull-querylog.py --archive %h/tv-analytics
ExecStartPost=/usr/bin/python3 $repo/scripts/analytics/build-dataset.py --archive %h/tv-analytics
EOF

cat > "$unit/tv-analytics.timer" <<EOF
[Unit]
Description=Nightly TV DNS archive

[Timer]
OnCalendar=*-*-* 03:15
Persistent=true

[Install]
WantedBy=timers.target
EOF

systemctl --user daemon-reload
systemctl --user enable --now tv-analytics.timer
systemctl --user list-timers tv-analytics.timer --no-legend
