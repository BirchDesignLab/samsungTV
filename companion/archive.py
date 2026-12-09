"""DNS log archive: pull new entries from the DNS server, merge into month files.

Archive layout (unchanged from scripts/analytics/pull-querylog.py):
<data>/YYYY-MM.ndjson, one entry per line: time, client, name, type, reason, status.
Deduplicated on (time, client, name, type). Kept forever, so entries outlive
the DNS server's own retention.
"""
import collections
import datetime as dt
import json
import os
import urllib.parse
import urllib.request

MONTH_FILE_LEN = len("YYYY-MM.ndjson")


def parse_time(s):
    """AdGuard writes nanoseconds; fromisoformat takes at most microseconds."""
    head, _, rest = s.partition(".")
    if rest:
        i = next((k for k, c in enumerate(rest) if c in "+-Z"), len(rest))
        s = head + "." + rest[:i][:6].ljust(6, "0") + rest[i:].replace("Z", "+00:00")
    return dt.datetime.fromisoformat(s)


def key(r):
    return (r["time"], r["client"], r["name"], r["type"])


def month_files(data):
    return sorted(fn for fn in os.listdir(data)
                  if len(fn) == MONTH_FILE_LEN and fn.endswith(".ndjson"))


def rows(data):
    """Every archived entry, oldest month first (streams; never all in memory)."""
    for fn in month_files(data):
        with open(os.path.join(data, fn), encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    yield json.loads(line)


def newest_time(data):
    files = month_files(data)
    if not files:
        return None
    last = None
    with open(os.path.join(data, files[-1]), encoding="utf-8") as f:
        for line in f:
            if line.strip():
                last = line
    return parse_time(json.loads(last)["time"]) if last else None


class AdGuard:
    """AdGuard Home's local API (read-only use)."""

    def __init__(self, base):
        self.base = base.rstrip("/")

    def entries(self, since=None, limit=1000):
        """Newest first. Stops once a whole page is older than `since`."""
        older = None
        while True:
            q = {"limit": str(limit)}
            if older:
                q["older_than"] = older
            with urllib.request.urlopen(self.base + "/control/querylog?" + urllib.parse.urlencode(q), timeout=60) as r:
                body = json.load(r)
            data = body.get("data") or []
            if not data:
                return
            fresh = False
            for e in data:
                if since and parse_time(e["time"]) < since:
                    continue
                fresh = True
                q_ = e.get("question") or {}
                yield {"time": e.get("time"), "client": e.get("client"), "name": q_.get("name"),
                       "type": q_.get("type"), "reason": e.get("reason"), "status": e.get("status")}
            nxt = body.get("oldest")
            if not fresh or not nxt or nxt == older:
                return
            older = nxt

    def stats(self):
        with urllib.request.urlopen(self.base + "/control/stats", timeout=3) as r:
            s = json.loads(r.read())
        return {"blocked": s.get("num_blocked_filtering"), "queries": s.get("num_dns_queries")}


def merge(data, new_rows):
    """Merge rows into their month files. Returns how many were new."""
    by_month = collections.defaultdict(list)
    for r in new_rows:
        by_month[(r["time"] or "unknown")[:7]].append(r)
    added = 0
    for month, rs in by_month.items():
        path = os.path.join(data, month + ".ndjson")
        have = {}
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                for line in f:
                    if line.strip():
                        r = json.loads(line)
                        have[key(r)] = r
        before = len(have)
        for r in rs:
            have.setdefault(key(r), r)
        if len(have) == before:
            continue
        added += len(have) - before
        out = sorted(have.values(), key=lambda r: parse_time(r["time"]))
        with open(path + ".tmp", "w", encoding="utf-8") as f:
            for r in out:
                f.write(json.dumps(r) + "\n")
        os.replace(path + ".tmp", path)
    return added


def pull(data, source, overlap_minutes=60):
    """Fetch what is new since the archive's newest entry (with overlap) and merge."""
    os.makedirs(data, exist_ok=True)
    newest = newest_time(data)
    since = newest - dt.timedelta(minutes=overlap_minutes) if newest else None
    return merge(data, list(source.entries(since)))
