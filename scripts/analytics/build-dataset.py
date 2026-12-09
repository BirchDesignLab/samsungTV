#!/usr/bin/env python3
"""Build the publishable TV DNS dataset from the private archive.

  python3 scripts/analytics/build-dataset.py --archive ~/tv-analytics

Reads <archive>/YYYY-MM.ndjson and <archive>/devices.json
({"samsung": {"client": "<LAN address>", "label": "Samsung RU7100"}}),
writes <archive>/public/<device>.json, one per device.

What a dataset holds (decided 2026-12-09): daily totals, per-category counts, and ad/telemetry
hostnames by name. Everything else rolls up into its category. No
addresses, no timestamps finer than the day (no hours: owner's viewing times stay private), no non-tracker hostnames.
Every query was answered by a filtering resolver: "blocked" means refused.
"""
import argparse
import collections
import datetime
import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))


def load_categories(path):
    with open(path, encoding="utf-8") as f:
        c = json.load(f)
    suffixes = sorted(c["suffixes"].items(), key=lambda kv: -len(kv[0]))

    def categorize(host):
        host = (host or "").lower().rstrip(".")
        if any(t in host for t in c["telemetry_hosts"]):
            return "telemetry"
        for suf, cat in suffixes:
            if host == suf or host.endswith("." + suf):
                return cat
        return "other"

    return c, categorize


def rows(archive):
    for fn in sorted(os.listdir(archive)):
        if len(fn) == len("YYYY-MM.ndjson") and fn.endswith(".ndjson"):
            with open(os.path.join(archive, fn), encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        yield json.loads(line)


def build(archive, client, label, cats, categorize):
    days = collections.OrderedDict()
    by_cat = collections.defaultdict(lambda: [0, 0])
    named = collections.defaultdict(lambda: [0, 0])
    for r in rows(archive):
        if r.get("client") != client:
            continue
        day = (r.get("time") or "")[:10]
        blocked = (r.get("reason") or "").startswith("Filtered")
        cat = categorize(r.get("name"))
        d = days.setdefault(day, {"q": 0, "b": 0, "cat": collections.defaultdict(lambda: [0, 0])})
        d["q"] += 1
        d["b"] += blocked
        d["cat"][cat][0] += 1
        d["cat"][cat][1] += blocked
        by_cat[cat][0] += 1
        by_cat[cat][1] += blocked
        if cat in cats["named"]:
            named[(r.get("name") or "").lower()][0] += 1
            named[(r.get("name") or "").lower()][1] += blocked

    days = collections.OrderedDict(sorted(days.items()))
    return {
        "device": label,
        "generated": datetime.date.today().isoformat(),
        "note": "Every lookup went through a DNS filter (AdGuard Home) with blocking on. "
                "'blocked' = the filter refused it. Lookups that bypass DNS are not seen.",
        "first_day": next(iter(days), None),
        "last_day": next(reversed(days), None) if days else None,
        "days_with_data": len(days),
        "totals": {"queries": sum(d["q"] for d in days.values()),
                   "blocked": sum(d["b"] for d in days.values())},
        "categories": [
            {"id": k, "label": cats["labels"][k], "queries": v[0], "blocked": v[1]}
            for k, v in sorted(by_cat.items(), key=lambda kv: -kv[1][0])
        ],
        "daily": [
            {"day": day, "queries": d["q"], "blocked": d["b"],
             "categories": {k: v for k, v in d["cat"].items()}}
            for day, d in days.items()
        ],
        "named": [
            {"name": n, "category": categorize(n), "queries": v[0], "blocked": v[1]}
            for n, v in sorted(named.items(), key=lambda kv: -kv[1][0])
        ],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--archive", default="~/tv-analytics")
    ap.add_argument("--categories", default=os.path.join(HERE, "categories.json"))
    a = ap.parse_args()
    archive = os.path.expanduser(a.archive)
    cats, categorize = load_categories(a.categories)
    with open(os.path.join(archive, "devices.json"), encoding="utf-8") as f:
        devices = json.load(f)
    out = os.path.join(archive, "public")
    os.makedirs(out, exist_ok=True)
    for slug, dev in devices.items():
        data = build(archive, dev["client"], dev.get("label", slug), cats, categorize)
        path = os.path.join(out, slug + ".json")
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1)
        os.replace(path + ".tmp", path)
        t = data["totals"]
        print(f"{slug}: {t['queries']} queries, {t['blocked']} blocked, {data['days_with_data']} days -> {path}")


if __name__ == "__main__":
    main()
