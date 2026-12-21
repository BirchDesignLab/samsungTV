#!/bin/sh
# Run the Companion (companion/) in Docker on this box, replacing the old
# helper service (samsungtv-brain) and the nightly archive timer (tv-analytics).
#
#   sh scripts/linux/install-companion.sh [MEDIA_DIR] [WATCH_APP]
#     MEDIA_DIR  videos the TV may play (default /mnt/pool/Videos)
#     WATCH_APP  app to open at TV power-on (default TizenBrew; "" = off)
#   sh scripts/linux/install-companion.sh --rollback   # container down, old services back
#
# Data stays in ~/tv-analytics (archive, devices.json, public/). The TV remote
# token is copied there from secrets/ so launches keep working without re-pairing.
set -eu
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
DATA="$HOME/tv-analytics"
COMPOSE="docker compose -f $REPO/companion/compose.yaml"

if [ "${1:-}" = "--rollback" ]; then
    $COMPOSE down || true
    systemctl --user enable --now samsungtv-brain.service tv-analytics.timer
    echo "rolled back: old helper + nightly timer running"; exit 0
fi

MEDIA="${1:-/mnt/pool/Videos}"
WATCH="${2-xvvl3S1bvH.TizenBrewStandalone}"

mkdir -p "$DATA"
[ -f "$DATA/tv-token.txt" ] || [ ! -f "$REPO/secrets/tv-token.txt" ] || cp "$REPO/secrets/tv-token.txt" "$DATA/tv-token.txt"

# Only the Samsung runs TizenBrew. A watch-only DNS client is never a launch target.
python3 - "$DATA/devices.json" "$WATCH" <<'EOF'
import json, sys
path, watch = sys.argv[1], sys.argv[2]
d = json.load(open(path))
dev = d["samsung"]
if watch: dev["watch"] = watch
else: dev.pop("watch", None)
json.dump(d, open(path, "w"))
print("devices:", d)
EOF

cat > "$REPO/companion/.env" <<EOF
COMPANION_DATA=$DATA
MEDIA_DIR=$MEDIA
UID=$(id -u)
GID=$(id -g)
EOF

# Old services off first: both want port 8787 and both would run a watcher.
systemctl --user disable --now samsungtv-brain.service 2>/dev/null || true
systemctl --user disable --now tv-analytics.timer 2>/dev/null || true

$COMPOSE up -d --build
sleep 8
docker logs --tail 5 tv-companion
curl -s "http://127.0.0.1:8787/healthz"; echo
