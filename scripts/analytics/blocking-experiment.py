#!/usr/bin/env python3
"""Compare the TV's DNS behaviour across blocking-mode arms (direction #4).

Reads <archive>/YYYY-MM.ndjson, <archive>/devices.json and
<archive>/experiment.json (written by scripts/linux/blocking-experiment.py).
Each lookup is assigned to the arm that was on at its timestamp, taken from
the switch log, not the day schedule.

Prints a per-arm table. Output contains hour-level counts: keep it local,
never publish it as is.

  python3 scripts/analytics/blocking-experiment.py --archive ~/tv-analytics [--device samsung]

Active hour = a clock hour with at least --active allowed (unblocked)
lookups, a rough "TV in use" proxy. Rates are per active hour so arms with
more viewing don't look worse. blocked/allowed is a second normaliser.
"""
import argparse, bisect, collections, datetime as dt, json, os, statistics


def parse_time(s):
    # AdGuard writes nanoseconds; fromisoformat takes at most microseconds.
    head, _, rest = s.partition(".")
    if rest:
        i = next((k for k, c in enumerate(rest) if c in "+-Z"), len(rest))
        s = head + "." + rest[:i][:6].ljust(6, "0") + rest[i:].replace("Z", "+00:00")
    return dt.datetime.fromisoformat(s)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--archive", required=True)
    ap.add_argument("--device", default="samsung")
    ap.add_argument("--active", type=int, default=10)
    ap.add_argument("--top", type=int, default=6)
    a = ap.parse_args()
    arc = os.path.expanduser(a.archive)

    with open(os.path.join(arc, "devices.json")) as f:
        client = json.load(f)[a.device]["client"]
    with open(os.path.join(arc, "experiment.json")) as f:
        exp = json.load(f)
    switches = sorted((parse_time(e["time"]), e["arm"]) for e in exp["log"])
    if not switches:
        raise SystemExit("no switches logged yet")
    times = [t for t, _ in switches]

    def arm_at(t):
        i = bisect.bisect_right(times, t) - 1
        return switches[i][1] if i >= 0 else None

    rows = []
    for fn in sorted(os.listdir(arc)):
        if len(fn) == len("YYYY-MM.ndjson") and fn.endswith(".ndjson"):
            with open(os.path.join(arc, fn)) as f:
                for line in f:
                    r = json.loads(line)
                    if r.get("client") != client:
                        continue
                    t = parse_time(r["time"])
                    arm = arm_at(t)
                    if arm:
                        rows.append((t, arm, r["name"], r.get("type"),
                                     (r.get("reason") or "").startswith("Filtered"), r.get("status")))
    rows.sort()

    by = collections.defaultdict(list)
    for row in rows:
        by[row[1]].append(row)

    print(f"{len(rows)} lookups since first switch {times[0]:%Y-%m-%d %H:%M}\n")
    hdr = f"{'arm':<10}{'days':>5}{'act.h':>7}{'lookups':>9}{'blocked':>9}{'blk/act.h':>11}{'alw/act.h':>11}{'blk/alw':>9}{'gap p50':>9}{'gap p10':>9}{'max/s':>7}  statuses"
    print(hdr)
    tops = {}
    for arm, rs in sorted(by.items()):
        allowed_h = collections.Counter(t.replace(minute=0, second=0, microsecond=0) for t, _, _, _, b, _ in rs if not b)
        active = {h for h, n in allowed_h.items() if n >= a.active}
        nact = max(len(active), 1)
        days = len({t.date() for t, *_ in rs})
        blk = [r for r in rs if r[4]]
        alw = len(rs) - len(blk)
        # Re-ask gap: same blocked (name, type), consecutive lookups under an hour apart.
        last, gaps = {}, []
        for t, _, name, typ, b, _ in rs:
            if not b:
                continue
            k = (name, typ)
            if k in last:
                g = (t - last[k]).total_seconds()
                if g < 3600:
                    gaps.append(g)
            last[k] = t
        per_s = collections.Counter(t.replace(microsecond=0) for t, *_ in blk)
        stat = collections.Counter(r[5] for r in blk)
        p50 = statistics.median(gaps) if gaps else float("nan")
        p10 = statistics.quantiles(gaps, n=10)[0] if len(gaps) >= 10 else float("nan")
        print(f"{arm:<10}{days:>5}{len(active):>7}{len(rs):>9}{len(blk):>9}"
              f"{len(blk)/nact:>11.1f}{alw/nact:>11.1f}{len(blk)/max(alw,1):>9.2f}"
              f"{p50:>9.1f}{p10:>9.1f}{max(per_s.values(), default=0):>7}  "
              + ", ".join(f"{k}:{v}" for k, v in stat.most_common()))
        tops[arm] = (collections.Counter(r[2] for r in blk), nact)

    print("\nTop blocked hosts, lookups per active hour")
    for arm, (c, nact) in sorted(tops.items()):
        print(f"  {arm}: " + ", ".join(f"{n} {v/nact:.0f}" for n, v in c.most_common(a.top)))


if __name__ == "__main__":
    main()
