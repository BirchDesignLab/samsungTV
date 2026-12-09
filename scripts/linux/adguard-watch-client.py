#!/usr/bin/env python3
"""Add a "watch only" client to AdGuard Home: its lookups are logged but never filtered.

For a TV we want data from without changing how it behaves (the Sony Bravia,
2026-12-09: the owner's main TV, no customizing). Per-client settings: no
filtering (lists and user rules both off), no safe browsing, parental control,
safe search or blocked services. The global blocking-mode experiment does not
touch it, since nothing is ever blocked for this client.

  python3 scripts/linux/adguard-watch-client.py add NAME IP
  python3 scripts/linux/adguard-watch-client.py list
  python3 scripts/linux/adguard-watch-client.py remove NAME

Runs on the Linux box (AdGuard API on 127.0.0.1:3000, no auth). The client must
also be allowed through the firewall: scripts/linux/allow-dns-client.sh.
"""
import json, sys, urllib.request

API = "http://127.0.0.1:3000"


def call(path, body=None):
    req = urllib.request.Request(API + path, method="POST" if body is not None else "GET")
    data = json.dumps(body).encode() if body is not None else None
    if data:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, data, timeout=10) as r:
        raw = r.read()
    return json.loads(raw) if raw.strip()[:1] in (b"{", b"[") else raw.decode()


def clients():
    return call("/control/clients").get("clients") or []


def main():
    if len(sys.argv) < 2 or sys.argv[1] not in ("add", "list", "remove"):
        sys.exit(__doc__)
    cmd = sys.argv[1]
    if cmd == "list":
        for c in clients():
            print(c["name"], c["ids"], "filtering" if c.get("filtering_enabled") else "watch only",
                  "(global settings)" if c.get("use_global_settings") else "")
        return
    if cmd == "remove":
        call("/control/clients/delete", {"name": sys.argv[2]})
        print("removed", sys.argv[2])
        return
    name, ip = sys.argv[2], sys.argv[3]
    if any(c["name"] == name for c in clients()):
        sys.exit(f"{name} already exists; remove it first")
    call("/control/clients/add", {
        "name": name,
        "ids": [ip],
        "tags": [],
        "use_global_settings": False,
        "filtering_enabled": False,
        "parental_enabled": False,
        "safebrowsing_enabled": False,
        "safe_search": {"enabled": False},
        "use_global_blocked_services": False,
        "blocked_services": [],
        "upstreams": [],
        "ignore_querylog": False,
        "ignore_statistics": False,
    })
    c = next(c for c in clients() if c["name"] == name)
    assert not c["filtering_enabled"] and not c["use_global_settings"], c
    print(f"added {name} {c['ids']}: watch only")


if __name__ == "__main__":
    main()
