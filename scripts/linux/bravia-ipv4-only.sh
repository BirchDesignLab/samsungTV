#!/bin/sh
# Make one AdGuard client (default: bravia) get answers with no IPv6 addresses.
#
# Why: the Bravia (Sony XBR-65X900H, Android TV) uses IPv6 from the router's
# advertisements, so its traffic skips this box even with Gateway = this box.
# Without AAAA answers its apps fall back to IPv4, which this box routes and logs.
#
# Chain: Bravia -> AdGuard (logged as "bravia", no filtering)
#        -> per-client upstream 127.0.0.1:5354 (dnsmasq, --filter-AAAA)
#        -> back to AdGuard 192.168.1.90:53 as client "v4relay" (no filtering, not logged)
#        -> AdGuard's usual encrypted upstreams.
#
#   sh scripts/linux/bravia-ipv4-only.sh up   [CLIENT]
#   sh scripts/linux/bravia-ipv4-only.sh down [CLIENT]
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)"
CLIENT="${2:-bravia}"
API=http://127.0.0.1:3000

py() { python3 - "$@"; }

case "${1:-}" in
up)
    docker compose -f "$HERE/dns-v4only/compose.yaml" up -d --build
    py "$API" "$CLIENT" <<'PY'
import json, sys, urllib.request
api, name = sys.argv[1], sys.argv[2]
def call(path, body=None):
    req = urllib.request.Request(api + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"}, method="POST" if body is not None else "GET")
    with urllib.request.urlopen(req, timeout=10) as r:
        raw = r.read()
    return json.loads(raw) if raw[:1] in (b"{", b"[") else None
clients = {c["name"]: c for c in call("/control/clients").get("clients") or []}
relay = {"name": "v4relay", "ids": ["192.168.1.90"], "tags": [], "use_global_settings": False,
         "filtering_enabled": False, "parental_enabled": False, "safebrowsing_enabled": False,
         "safe_search": {"enabled": False}, "use_global_blocked_services": False, "blocked_services": [],
         "upstreams": [], "ignore_querylog": True, "ignore_statistics": True}
if "v4relay" not in clients:
    call("/control/clients/add", relay)
c = dict(clients[name]); c["upstreams"] = ["127.0.0.1:5354"]
call("/control/clients/update", {"name": name, "data": c})
print(name, "->", c["upstreams"], "| v4relay present")
PY
    ;;
down)
    py "$API" "$CLIENT" <<'PY'
import json, sys, urllib.request
api, name = sys.argv[1], sys.argv[2]
def call(path, body=None):
    req = urllib.request.Request(api + path, data=json.dumps(body).encode() if body is not None else None,
                                 headers={"Content-Type": "application/json"}, method="POST" if body is not None else "GET")
    with urllib.request.urlopen(req, timeout=10) as r:
        raw = r.read()
    return json.loads(raw) if raw[:1] in (b"{", b"[") else None
clients = {c["name"]: c for c in call("/control/clients").get("clients") or []}
c = dict(clients[name]); c["upstreams"] = []
call("/control/clients/update", {"name": name, "data": c})
if "v4relay" in clients:
    call("/control/clients/delete", {"name": "v4relay"})
print(name, "-> default upstreams; v4relay removed")
PY
    docker compose -f "$HERE/dns-v4only/compose.yaml" down
    ;;
*) sed -n 2,16p "$0"; exit 1 ;;
esac
