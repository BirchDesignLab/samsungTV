#!/usr/bin/env python3
"""Outside-in check over IPv6: can the internet open TCP connections to LAN devices' global addresses?

IPv6 has no NAT, so only the gateway's firewall stands between these addresses and the internet.
Uses the Globalping API (api.globalping.io, run by jsDelivr): probes around the world try an HTTP
request to [address]:port and report whether the TCP connection was established; a second measurement
pings the address. Sends the listed addresses and ports to Globalping. OUTSIDE the LAN: owner's OK needed.

  python scripts/netscan/external-check-ipv6.py --out netscan/<date>/external \
      --target "2600:1700:ade0:ada0::45|22,80,443|laptop" [--target ...]

Runs two control checks first (a public resolver's open port and a silent one) and refuses to
continue if they do not come back as expected. Results go to external-ipv6.json.
"""
import argparse
import ipaddress
import json
import os
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

API = "https://api.globalping.io/v1/measurements"
HDR = {"Content-Type": "application/json", "User-Agent": "curl/8"}
CONTROL = "2606:4700:4700::1111"


def measure(body):
    for attempt in range(4):
        try:
            req = urllib.request.Request(API, data=json.dumps(body).encode(), headers=HDR)
            with urllib.request.urlopen(req, timeout=30) as r:
                mid = json.load(r)["id"]
            break
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 3:
                time.sleep(30)
                continue
            return {"error": "HTTP %d %s" % (e.code, e.read().decode()[:200])}
        except Exception as e:
            return {"error": str(e)[:200]}
    for _ in range(30):
        time.sleep(1.5)
        try:
            with urllib.request.urlopen(urllib.request.Request(API + "/" + mid, headers=HDR), timeout=30) as r:
                d = json.load(r)
        except Exception:
            continue
        if d.get("status") != "in-progress":
            return d
    return {"error": "timed out waiting for the measurement"}


def tcp_check(addr, port, probes):
    d = measure({"type": "http", "target": addr, "limit": probes,
                 "measurementOptions": {"port": port, "protocol": "HTTPS" if port in (443, 8443, 8002) else "HTTP",
                                        "request": {"method": "HEAD", "path": "/"}}})
    out = {"address": addr, "port": port, "probes": []}
    if "results" not in d:
        out["verdict"], out["error"] = "error", d.get("error", "no results")
        return out
    for r in d["results"]:
        res = r["result"]
        connected = (res.get("timings") or {}).get("tcp") is not None or res.get("statusCode") is not None
        raw = (res.get("rawOutput") or "").strip().split("\n")[0][:100]
        out["probes"].append({"from": "%s/%s" % (r["probe"]["country"], r["probe"]["city"]), "connected": connected, "raw": raw})
    if any(p["connected"] for p in out["probes"]):
        out["verdict"] = "OPEN"
    elif any("refused" in p["raw"].lower() for p in out["probes"]):
        out["verdict"] = "refused"
    else:
        out["verdict"] = "no answer"
    return out


def ping_check(addr, probes):
    d = measure({"type": "ping", "target": addr, "limit": probes, "measurementOptions": {"packets": 3}})
    if "results" not in d:
        return {"address": addr, "verdict": "error", "error": d.get("error", "no results")}
    rcv = sum((r["result"].get("stats") or {}).get("rcv") or 0 for r in d["results"])
    return {"address": addr, "verdict": "answers ping" if rcv else "no ping reply", "replies": rcv}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--target", action="append", required=True, help='"address|port,port|label"')
    ap.add_argument("--probes", type=int, default=2)
    a = ap.parse_args()
    targets = []
    for t in a.target:
        addr, ports, label = t.split("|")
        ip = ipaddress.ip_address(addr)
        if ip.version != 6 or not ip.is_global:
            raise SystemExit("not a global IPv6 address: %s" % addr)
        targets.append((addr, [int(p) for p in ports.split(",")], label))

    print("controls (public resolver %s)" % CONTROL, flush=True)
    c_open, c_silent = tcp_check(CONTROL, 443, 2), tcp_check(CONTROL, 22, 2)
    print("  port 443: %s (expect OPEN)   port 22: %s (expect no answer)" % (c_open["verdict"], c_silent["verdict"]), flush=True)
    if c_open["verdict"] != "OPEN" or c_silent["verdict"] != "no answer":
        raise SystemExit("controls did not behave as expected; not testing your addresses. %s %s" % (c_open, c_silent))

    jobs = [(addr, port, label) for addr, ports, label in targets for port in ports]
    with ThreadPoolExecutor(4) as ex:
        tcp = list(ex.map(lambda j: dict(tcp_check(j[0], j[1], a.probes), label=j[2]), jobs))
        pings = list(ex.map(lambda t: dict(ping_check(t[0], a.probes), label=t[2]), targets))
    for label in dict.fromkeys(t[2] for t in targets):
        print("\n%s" % label)
        for p in pings:
            if p["label"] == label:
                print("  %-42s %s" % (p["address"], p["verdict"]))
        for r in tcp:
            if r["label"] == label:
                print("  %-42s tcp %-6d %-10s %s" % (r["address"], r["port"], r["verdict"],
                      "; ".join("%s: %s" % (q["from"], q["raw"]) for q in r["probes"])[:110] if r["verdict"] != "no answer" else ""))
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "external-ipv6.json"), "w", encoding="utf-8") as f:
        json.dump({"service": "api.globalping.io", "checked": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                   "controls": [c_open, c_silent], "tcp": tcp, "ping": pings}, f, indent=1)
    opened = ["%s port %d (%s)" % (r["address"], r["port"], r["label"]) for r in tcp if r["verdict"] == "OPEN"]
    errs = [r for r in tcp if r["verdict"] == "error"]
    print("\n%d TCP checks. Reachable from the internet: %s%s" % (len(tcp), opened or "none", "; %d errors" % len(errs) if errs else ""))


if __name__ == "__main__":
    main()
