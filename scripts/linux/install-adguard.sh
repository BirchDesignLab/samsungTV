#!/usr/bin/env bash
# Moves the TV's DNS filter (AdGuard Home) from the Windows PC to this always-on
# Linux machine. Needs sudo (port 53, /opt, systemd). Run it yourself or have it
# run with the owner's OK; read it first.
#
#   sudo scripts/linux/install-adguard.sh [LAN_IP] [TV_IP]
#     LAN_IP  this machine's LAN address to answer DNS on (default: first 192.168.* address)
#     TV_IP   default 192.168.1.77 (only used for the firewall rule)
#
# What it does:
#   1. downloads the pinned official release (same version the PC ran) from
#      github.com/AdguardTeam/AdGuardHome and checks its SHA-256 against the
#      release's checksums.txt; a mismatch stops here
#   2. unpacks to /opt/AdGuardHome, writes its config from config/AdGuardHome.yaml
#      with the DNS bind address changed to LAN_IP (web UI stays on 127.0.0.1:3000,
#      no login, not reachable from the network)
#   3. installs + starts the systemd service (AdGuardHome -s install)
#   4. if ufw is active: allows DNS (53 tcp+udp) from TV_IP only
# It binds LAN_IP:53 specifically, so systemd-resolved (127.0.0.53) is untouched.
# An existing /opt/AdGuardHome/AdGuardHome.yaml is kept, not overwritten.
# After it runs, on the TV: Settings > General > Network > Network Status >
# IP Settings > DNS = LAN_IP. The block count on the TV's home screen then comes
# from this machine (the helper reads 127.0.0.1:3000).
# Remove: sudo /opt/AdGuardHome/AdGuardHome -s uninstall; sudo rm -rf /opt/AdGuardHome
set -euo pipefail
VERSION="v0.107.80"
REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
LAN_IP="${1:-$(hostname -I | tr ' ' '\n' | grep -m1 '^192\.168\.')}"
TV_IP="${2:-192.168.1.77}"
DEST=/opt/AdGuardHome

[ "$(id -u)" = 0 ] || { echo "run with sudo" >&2; exit 1; }
[ -n "$LAN_IP" ] || { echo "could not find a 192.168.* address; pass LAN_IP" >&2; exit 1; }
case "$(uname -m)" in
  x86_64) ARCH=amd64 ;; aarch64) ARCH=arm64 ;; armv7l) ARCH=armv7 ;; armv6l) ARCH=armv6 ;;
  *) echo "unsupported CPU: $(uname -m)" >&2; exit 1 ;;
esac
NAME="AdGuardHome_linux_${ARCH}.tar.gz"
BASE="https://github.com/AdguardTeam/AdGuardHome/releases/download/${VERSION}"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT

echo "Downloading $NAME $VERSION"
curl -fsSL -o "$TMP/$NAME" "$BASE/$NAME"
curl -fsSL -o "$TMP/checksums.txt" "$BASE/checksums.txt"
WANT="$(grep " [.*/]*${NAME}\$" "$TMP/checksums.txt" | awk '{print $1}' | head -1)"
GOT="$(sha256sum "$TMP/$NAME" | awk '{print $1}')"
[ -n "$WANT" ] && [ "$WANT" = "$GOT" ] || { echo "SHA-256 mismatch (want '$WANT', got '$GOT'). Nothing installed." >&2; exit 1; }
echo "SHA-256 ok: $GOT"

if [ -x "$DEST/AdGuardHome" ]; then "$DEST/AdGuardHome" -s stop 2>/dev/null || true; fi
mkdir -p "$DEST"
tar -xzf "$TMP/$NAME" -C "$TMP"
install -m 0755 "$TMP/AdGuardHome/AdGuardHome" "$DEST/AdGuardHome"

if [ -f "$DEST/AdGuardHome.yaml" ]; then
  echo "Keeping existing $DEST/AdGuardHome.yaml"
else
  sed -E "s/^(    - )192\.168\.1\.88( .*)?\$/\1${LAN_IP}/" "$REPO/config/AdGuardHome.yaml" > "$DEST/AdGuardHome.yaml"
  chmod 600 "$DEST/AdGuardHome.yaml"
  grep -q "    - ${LAN_IP}\$" "$DEST/AdGuardHome.yaml" || { echo "config rewrite failed" >&2; exit 1; }
fi

"$DEST/AdGuardHome" -s install 2>/dev/null || true   # already installed is fine
"$DEST/AdGuardHome" -s start 2>/dev/null || "$DEST/AdGuardHome" -s restart
sleep 3
"$DEST/AdGuardHome" -s status || true

if command -v ufw >/dev/null && ufw status | grep -q "Status: active"; then
  ufw allow from "$TV_IP" to any port 53 proto udp comment 'TV DNS filter' >/dev/null
  ufw allow from "$TV_IP" to any port 53 proto tcp comment 'TV DNS filter' >/dev/null
  echo "ufw: DNS allowed from $TV_IP"
fi

echo
echo "Check (blocked name should give 0.0.0.0, the other a real address):"
echo "  dig +short @${LAN_IP} samsungads.com ; dig +short @${LAN_IP} example.com"
echo "Then set the TV's DNS to ${LAN_IP}."
