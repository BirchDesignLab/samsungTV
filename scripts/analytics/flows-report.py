#!/usr/bin/env python3
"""What each TV actually talks to, from the gateway capture (direction #3).

Reads <data>/capture/flows-*.ndjson and hello-*.ndjson (tv-capture.py).
Each flow is named by the TLS/QUIC server name or HTTP host seen when it
opened (same TV, same destination IP, most recent hello before the flow
started). Flows with no name: plain TCP/UDP or a hardcoded IP.

  python3 scripts/analytics/flows-report.py --data ~/tv-analytics [--device samsung] [--since 2026-12-10]

Sections per device: totals, top destinations by bytes, upload-heavy
destinations (more up than down: telemetry, ACR fingerprints), beacons
(connections at a steady cadence), DNS bypass, unnamed destinations.
Output is private (hostnames, timings): keep it local.
"""
import argparse, bisect, collections, datetime as dt, glob, json, os, statistics


def parse(s):
    return dt.datetime.fromisoformat(s)


def load(pattern, since):
    for path in sorted(glob.glob(pattern)):
        with open(path, encoding="utf-8") as f:
            for line in f:
                if line.strip():
                    r = json.loads(line)
                    if not since or (r.get("end") or r.get("time")) >= since:
                        yield r


def size(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024:
            return f"{n:.0f} {unit}"
        n /= 1024
    return f"{n:.1f} TB"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="~/tv-analytics")
    ap.add_argument("--device")
    ap.add_argument("--since", help="YYYY-MM-DD")
    ap.add_argument("--top", type=int, default=15)
    a = ap.parse_args()
    cap = os.path.join(os.path.expanduser(a.data), "capture")

    hellos = collections.defaultdict(list)       # (dev, dst) -> [(t, name)]
    bypass = collections.defaultdict(list)
    for h in load(os.path.join(cap, "hello-*.ndjson"), a.since):
        if h["kind"] == "dns-bypass":
            bypass[h["dev"]].append(h)
        elif h.get("name"):
            hellos[(h["dev"], h["dst"])].append((parse(h["time"]), h["name"]))
    for v in hellos.values():
        v.sort()

    def name_for(dev, dst, start):
        hs = hellos.get((dev, dst))
        if not hs:
            return None
        i = bisect.bisect_right([t for t, _ in hs], start + dt.timedelta(seconds=2)) - 1
        return hs[i][1] if i >= 0 else hs[0][1]

    per = collections.defaultdict(lambda: collections.defaultdict(lambda: {"up": 0, "down": 0, "n": 0, "starts": []}))
    totals = collections.defaultdict(lambda: [0, 0, 0])
    span = {}
    for fl in load(os.path.join(cap, "flows-*.ndjson"), a.since):
        dev = fl["dev"]
        if a.device and dev != a.device:
            continue
        end = parse(fl["end"])
        start = end - dt.timedelta(seconds=fl["dur"])
        name = name_for(dev, fl["dst"], start) or f"[{fl['dst']}:{fl['dport']}/{fl['proto']}]"
        d = per[dev][name]
        d["up"] += fl["up_bytes"]; d["down"] += fl["down_bytes"]; d["n"] += 1; d["starts"].append(start)
        t = totals[dev]; t[0] += fl["up_bytes"]; t[1] += fl["down_bytes"]; t[2] += 1
        lo, hi = span.get(dev, (start, end))
        span[dev] = (min(lo, start), max(hi, end))

    for dev in sorted(per):
        lo, hi = span[dev]
        up, down, n = totals[dev]
        print(f"\n=== {dev}: {n} connections, up {size(up)}, down {size(down)}  ({lo:%m-%d %H:%M} .. {hi:%m-%d %H:%M})")
        rows = per[dev]

        print("\n  Top by bytes (down / up / connections)")
        for name, d in sorted(rows.items(), key=lambda kv: -(kv[1]["up"] + kv[1]["down"]))[:a.top]:
            print(f"    {size(d['down']):>9} {size(d['up']):>9} {d['n']:>6}  {name}")

        print("\n  Upload-heavy (up > down, at least 10 KB up)")
        heavy = [(n_, d) for n_, d in rows.items() if d["up"] > d["down"] and d["up"] >= 10240]
        for name, d in sorted(heavy, key=lambda kv: -kv[1]["up"])[:a.top] or []:
            print(f"    up {size(d['up']):>9}  down {size(d['down']):>9} {d['n']:>6}  {name}")
        if not heavy:
            print("    none")

        print("\n  Beacons (8+ connections, steady gap: spread < 25% of median)")
        beacons = []
        for name, d in rows.items():
            s = sorted(d["starts"])
            if len(s) < 8:
                continue
            gaps = [(b - a_).total_seconds() for a_, b in zip(s, s[1:]) if (b - a_).total_seconds() > 1]
            if len(gaps) < 7:
                continue
            med = statistics.median(gaps)
            q = statistics.quantiles(gaps, n=4)
            if med > 0 and (q[2] - q[0]) / med < 0.25:
                beacons.append((med, name, len(s)))
        for med, name, cnt in sorted(beacons):
            print(f"    every {med:>7.0f} s  x{cnt:<5} {name}")
        if not beacons:
            print("    none yet")

        print("\n  DNS sent somewhere other than the filter")
        bp = collections.Counter((h["dst"], h["dport"], h.get("name") or "") for h in bypass.get(dev, []))
        for (dst, port, q), c in bp.most_common(a.top):
            print(f"    x{c:<5} {dst}:{port}  {q}")
        if not bp:
            print("    none")

        unnamed = [(k, d) for k, d in rows.items() if k.startswith("[")]
        print(f"\n  Unnamed destinations (no TLS name or HTTP host seen): {len(unnamed)}")
        for name, d in sorted(unnamed, key=lambda kv: -(kv[1]["up"] + kv[1]["down"]))[:a.top]:
            print(f"    {size(d['down']):>9} {size(d['up']):>9} {d['n']:>6}  {name}")


if __name__ == "__main__":
    main()
