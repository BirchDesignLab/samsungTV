#!/usr/bin/env python3
"""Outside-in check: which TCP ports on this connection's public IPv4 answer from the internet?

Asks ifconfig.co to connect back to the address the request comes from, one port at a time
(https://ifconfig.co/port/<n>). Sends nothing but the port number; the service sees the public IP
because that is where the request comes from. Sends traffic OUTSIDE the LAN: run only with the owner's OK.

  python scripts/netscan/external-check.py --out netscan/<date>/external [--ports 22,80,443]

"reachable: false" covers both closed and silently dropped. Results go to external-ipv4.json.
"""
import argparse
import json
import os
import time
import urllib.error
import urllib.request

DEFAULT = [21, 22, 23, 25, 53, 80, 81, 110, 135, 139, 143, 443, 445, 554, 993, 995, 1723, 1900, 2080, 3306, 3389,
           5000, 5060, 5357, 5900, 7547, 8000, 8001, 8002, 8080, 8443, 8888, 9000, 10999, 21118, 22000, 26101,
           32400, 49000, 49152, 51001, 51002, 51010, 61001, 62078]
WHY = {7547: "TR-069 remote management", 21118: "RustDesk direct access", 22000: "Syncthing", 26101: "TV debug bridge",
       2080: "gateway redirect", 49152: "old AT&T gateway proxy bug", 61001: "AT&T gateway internal",
       8001: "TV control API", 8002: "TV control API (TLS)", 445: "SMB", 3389: "RDP", 22: "SSH", 80: "HTTP", 443: "HTTPS"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--ports", default=",".join(str(p) for p in DEFAULT))
    ap.add_argument("--delay", type=float, default=1.5)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    opener.addheaders = [("User-Agent", "curl/8"), ("Accept", "application/json")]
    res, ip = [], None
    for port in [int(p) for p in a.ports.split(",")]:
        for attempt in range(4):
            try:
                with opener.open("https://ifconfig.co/port/%d" % port, timeout=25) as r:
                    d = json.loads(r.read().decode())
                ip = d.get("ip", ip)
                res.append({"port": port, "reachable": bool(d.get("reachable")), "note": WHY.get(port, "")})
                print("%-6d %-12s %s" % (port, "REACHABLE" if d.get("reachable") else "not reachable", WHY.get(port, "")), flush=True)
                break
            except urllib.error.HTTPError as e:
                if e.code == 429 and attempt < 3:
                    time.sleep(20 * (attempt + 1))
                    continue
                res.append({"port": port, "reachable": None, "error": "HTTP %d" % e.code})
                print("%-6d error HTTP %d" % (port, e.code), flush=True)
                break
            except Exception as e:
                res.append({"port": port, "reachable": None, "error": str(e)[:80]})
                print("%-6d error %s" % (port, str(e)[:80]), flush=True)
                break
        time.sleep(a.delay)
    out = {"service": "ifconfig.co/port", "public_ip": ip, "checked": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "results": res}
    with open(os.path.join(a.out, "external-ipv4.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)
    opened = [r["port"] for r in res if r["reachable"]]
    failed = [r["port"] for r in res if r["reachable"] is None]
    print("\n%s: %d ports checked, reachable: %s%s" % (ip, len(res), opened or "none", ", errors on %s" % failed if failed else ""))


if __name__ == "__main__":
    main()
