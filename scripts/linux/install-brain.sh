#!/usr/bin/env bash
# Installs the TV helper ("brain") on the always-on Linux machine as a systemd
# *user* service, so nothing has to keep running on the Windows PC.
# No sudo needed, except one optional line printed at the end (linger).
#
#   scripts/linux/install-brain.sh [MEDIA_DIR] [TV_IP]
#     MEDIA_DIR  folder of videos the TV's Media page may list/play (default ~/Videos)
#     TV_IP      default 192.168.1.77
#
# What it does:
#   1. python venv in ~/.local/share/samsungtv-brain with websocket-client
#   2. ~/.config/systemd/user/samsungtv-brain.service running
#        brain/server.py --host 0.0.0.0 --port 8787 --tv TV_IP --media MEDIA_DIR --watch
#      (--watch: when the TV turns on, open TizenBrew, which autolaunches Home)
#      from this checkout (git pull + restart the service to update)
#   3. enables and starts it
# The helper has no login: anyone on the LAN can list and stream MEDIA_DIR and
# open apps on the TV. Home LAN only; do not port-forward 8787.
# Pair with the TV once (TV on, press Allow on its screen):
#   ~/.local/share/samsungtv-brain/bin/python brain/server.py --pair
# Remove: systemctl --user disable --now samsungtv-brain; rm the unit and the venv.
set -euo pipefail
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
MEDIA="${1:-$HOME/Videos}"
TV="${2:-192.168.1.77}"
VENV="$HOME/.local/share/samsungtv-brain"
UNIT="$HOME/.config/systemd/user/samsungtv-brain.service"

[ -d "$MEDIA" ] || { echo "media folder not found: $MEDIA" >&2; exit 1; }
python3 -m venv "$VENV"
"$VENV/bin/pip" install --quiet --upgrade pip websocket-client

mkdir -p "$(dirname "$UNIT")"
cat > "$UNIT" <<EOF
[Unit]
Description=Samsung TV helper (brain): media, app launch
After=network-online.target

[Service]
WorkingDirectory=$REPO
ExecStart=$VENV/bin/python $REPO/brain/server.py --host 0.0.0.0 --port 8787 --tv $TV --media "$MEDIA" --watch
Restart=on-failure
RestartSec=5

[Install]
WantedBy=default.target
EOF

systemctl --user daemon-reload
systemctl --user enable --now samsungtv-brain.service
sleep 2
systemctl --user --no-pager --lines=5 status samsungtv-brain.service || true
echo
echo "check:  curl -s http://127.0.0.1:8787/api/media | head -c 300"
echo "To keep it running when nobody is logged in (needs sudo, once):"
echo "  sudo loginctl enable-linger $USER"
