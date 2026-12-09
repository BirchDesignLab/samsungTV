#!/usr/bin/env python3
"""Pull an AdGuard Home query log through its local API and summarise it.

Read-only: only GETs /control/querylog. Run it on the machine that hosts
AdGuard Home (the web UI listens on 127.0.0.1:3000 only).

  python scripts/analytics/pull-querylog.py --out tools/analytics/pc
  python scripts/analytics/pull-querylog.py --base http://127.0.0.1:3000 --client 192.168.1.77

Writes <out>/querylog.ndjson (one trimmed entry per line: time, client, name,
type, reason, status) and <out>/summary.json, and prints the summary.
<out> should stay under a gitignored folder: the log is private.

"Blocked" = reason starts with "Filtered". An "active hour" is a clock hour
with at least one query from the client.
"""
import argparse
import collections
import json
import os
import urllib.parse
import urllib.request


def pages(base, limit):
    older = None
    while True:
        q = {"limit": str(limit)}
        if older:
            q["older_than"] = older
        url = base + "/control/querylog?" + urllib.parse.urlencode(q)
        with urllib.request.urlopen(url, timeout=60) as r:
            body = json.load(r)
        data = body.get("data") or []
        if not data:
            return
        yield data
        nxt = body.get("oldest")
        if not nxt or nxt == older:
            return
        older = nxt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base", default="http://127.0.0.1:3000")
    ap.add_argument("--out", default="tools/analytics/log")
    ap.add_argument("--client", default="192.168.1.77", help="TV address")
    ap.add_argument("--limit", type=int, default=1000)
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    seen = set()
    rows = []
    for data in pages(a.base.rstrip("/"), a.limit):
        for e in data:
            q = e.get("question") or {}
            row = {
                "time": e.get("time"),
                "client": e.get("client"),
                "name": q.get("name"),
                "type": q.get("type"),
                "reason": e.get("reason"),
                "status": e.get("status"),
            }
            key = (row["time"], row["client"], row["name"], row["type"])
            if key in seen:
                continue
            seen.add(key)
            rows.append(row)
    rows.sort(key=lambda r: r["time"] or "")

    with open(os.path.join(a.out, "querylog.ndjson"), "w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r) + "\n")

    tv = [r for r in rows if r["client"] == a.client]
    days = collections.OrderedDict()
    names = collections.Counter()
    blocked_names = collections.Counter()
    for r in tv:
        t = r["time"] or ""
        day, hour = t[:10], t[:13]
        d = days.setdefault(day, {"queries": 0, "blocked": 0, "hours": set(), "names": set()})
        d["queries"] += 1
        d["hours"].add(hour)
        d["names"].add(r["name"])
        names[r["name"]] += 1
        if (r["reason"] or "").startswith("Filtered"):
            d["blocked"] += 1
            blocked_names[r["name"]] += 1

    summary = {
        "base": a.base,
        "client": a.client,
        "total_entries": len(rows),
        "client_entries": len(tv),
        "client_blocked": sum(d["blocked"] for d in days.values()),
        "first": tv[0]["time"] if tv else None,
        "last": tv[-1]["time"] if tv else None,
        "distinct_names": len(names),
        "days_with_data": len(days),
        "active_hours": sum(len(d["hours"]) for d in days.values()),
        "per_day": [
            {
                "day": day,
                "queries": d["queries"],
                "blocked": d["blocked"],
                "active_hours": len(d["hours"]),
                "first_hour": min(d["hours"])[11:],
                "last_hour": max(d["hours"])[11:],
                "distinct_names": len(d["names"]),
            }
            for day, d in days.items()
        ],
        "top_names": names.most_common(25),
        "top_blocked": blocked_names.most_common(25),
        "other_clients": collections.Counter(
            r["client"] for r in rows if r["client"] != a.client
        ).most_common(10),
    }
    with open(os.path.join(a.out, "summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
