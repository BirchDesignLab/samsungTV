#!/bin/sh
# Daily rotation for the blocking-mode experiment (direction #4).
# Installs a systemd user timer that runs `blocking-experiment.py rotate` at
# 04:00 (TV usually off). rotate is idempotent and falls back to the baseline
# once the schedule ends, so the timer can be left installed.
#
#   sh scripts/linux/install-blocking-experiment.sh            # install + enable
#   python3 scripts/linux/blocking-experiment.py start          # make the schedule, switch now
#   sh scripts/linux/install-blocking-experiment.sh --remove    # timer off (mode left as is; run `stop` first)
set -eu
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
UNIT="$HOME/.config/systemd/user"

if [ "${1:-}" = "--remove" ]; then
    systemctl --user disable --now blocking-rotate.timer 2>/dev/null || true
    rm -f "$UNIT/blocking-rotate.service" "$UNIT/blocking-rotate.timer"
    systemctl --user daemon-reload
    echo "removed"; exit 0
fi

mkdir -p "$UNIT" "$HOME/tv-analytics"
cat > "$UNIT/blocking-rotate.service" <<EOF
[Unit]
Description=Blocking-mode experiment: switch to today's arm

[Service]
Type=oneshot
ExecStart=/usr/bin/python3 $REPO/scripts/linux/blocking-experiment.py rotate
EOF
cat > "$UNIT/blocking-rotate.timer" <<EOF
[Unit]
Description=Daily blocking-mode rotation

[Timer]
OnCalendar=*-*-* 04:00
Persistent=true

[Install]
WantedBy=timers.target
EOF
systemctl --user daemon-reload
systemctl --user enable --now blocking-rotate.timer
systemctl --user list-timers blocking-rotate.timer --no-pager
