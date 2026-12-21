"""Public dataset + live summary, built from the private archive.

What a public dataset holds (decided 2026-12-09): daily totals, per-category
counts, and ad/telemetry hostnames by name. Everything else rolls up into its
category. No addresses, no timestamps finer than the day (no hours: viewing
times stay private), no non-tracker hostnames.
"""
import collections
import datetime as dt
import json
import os

from companion import archive

HERE = os.path.dirname(os.path.abspath(__file__))
CATEGORIES = os.path.join(HERE, "categories.json")
NOTE = ("DNS requests logged by AdGuard Home. 'blocked' counts filtered requests, "
        "including repeat attempts. Devices can be monitored without blocking. "
        "Traffic that bypasses this resolver is not seen.")


def load_categories(path=CATEGORIES, override=None):
    with open(path, encoding="utf-8") as f:
        c = json.load(f)
    if override and os.path.exists(override):
        with open(override, encoding="utf-8") as f:
            o = json.load(f)
        c["suffixes"].update(o.get("suffixes", {}))
        c["telemetry_hosts"] += o.get("telemetry_hosts", [])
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


def build(rows, client, label, cats, categorize, today=None, tz=None):
    """Returns (public dataset, today's {queries, blocked}). Streams rows once."""
    today = today or dt.datetime.now(tz).date().isoformat()
    days = {}
    by_cat = collections.defaultdict(lambda: [0, 0])
    named = collections.defaultdict(lambda: [0, 0])
    for r in rows:
        if r.get("client") != client:
            continue
        # Logs can include UTC and local offsets in the same archive. Use the
        # host's local midnight (including DST) for both the graph and Home.
        day = archive.parse_time(r["time"]).astimezone(tz).date().isoformat()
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
            n = (r.get("name") or "").lower()
            named[n][0] += 1
            named[n][1] += blocked

    order = sorted(days)
    public = {
        "device": label,
        "generated": today,
        "note": NOTE,
        "first_day": order[0] if order else None,
        "last_day": order[-1] if order else None,
        "days_with_data": len(order),
        "totals": {"queries": sum(d["q"] for d in days.values()),
                   "blocked": sum(d["b"] for d in days.values())},
        "categories": [
            {"id": k, "label": cats["labels"][k], "queries": v[0], "blocked": v[1]}
            for k, v in sorted(by_cat.items(), key=lambda kv: -kv[1][0])
        ],
        "daily": [
            {"day": day, "queries": days[day]["q"], "blocked": days[day]["b"],
             "categories": dict(days[day]["cat"])}
            for day in order
        ],
        "named": [
            {"name": n, "category": categorize(n), "queries": v[0], "blocked": v[1]}
            for n, v in sorted(named.items(), key=lambda kv: -kv[1][0])
        ],
    }
    t = days.get(today)
    return public, {"queries": t["q"] if t else 0, "blocked": t["b"] if t else 0}


def summary(slug, public, today_counts, top=10):
    """Small payload for the TV screen."""
    return {
        "device": slug,
        "label": public["device"],
        "day": public["generated"],
        "today": today_counts,
        "all": dict(public["totals"], days=public["days_with_data"], since=public["first_day"]),
        "categories": public["categories"],
        "named": public["named"][:top],
        "updated": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
    }


def rebuild(data, devices, cats, categorize):
    """Write <data>/public/<slug>.json for every device. Returns {slug: summary}."""
    out = os.path.join(data, "public")
    os.makedirs(out, exist_ok=True)
    result = {}
    day = dt.date.today().isoformat()
    for slug, dev in devices.items():
        public, today = build(archive.rows(data), dev["client"], dev.get("label", slug), cats, categorize, day)
        path = os.path.join(out, slug + ".json")
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(public, f, indent=1)
        os.replace(path + ".tmp", path)
        result[slug] = summary(slug, public, today)
    return result
