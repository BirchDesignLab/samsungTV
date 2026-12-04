#!/usr/bin/env python3
"""Turn the saved gateway pages (gateway-pages.py output) into gateway.json: device list + key/value status.

  python scripts/netscan/parse-gateway.py netscan/<date>/raw/gateway
"""
import json
import os
import re
import sys


def lines(path):
    with open(path, encoding="utf-8") as f:
        return [l.strip(" |\t") for l in f.read().split("\n")]


def devices(d):
    rows, cur, key = [], None, None
    for l in lines(os.path.join(d, "devices.txt")):
        if not l:
            continue
        if l == "MAC Address":
            cur = {"ipv6": []}
            rows.append(cur)
            key = "mac"
            continue
        if cur is None:
            continue
        if l in ("IPv4 Address / Name", "Name", "Last Activity", "Status", "Allocation", "Connection Type",
                 "Connection Speed", "Mesh Client", "IPv6 Address", "Type", "Valid Lifetime", "Preferred Lifetime"):
            key = l
            continue
        if l.startswith("Help") or l.startswith("Scan for devices") or l.startswith("Clear and Rescan"):
            key = None
            continue
        if key == "mac":
            cur["mac"] = l
        elif key == "IPv4 Address / Name":
            if re.match(r"\d+\.\d+\.\d+\.\d+$", l):
                cur["ip"] = l
            else:
                cur["name"] = l.lstrip("/ ").strip()
        elif key == "Name":
            cur["name"] = l
        elif key == "Last Activity":
            cur["last_activity"] = l
        elif key == "Status":
            cur["status"] = l
        elif key == "Allocation":
            cur["allocation"] = l
        elif key == "Connection Type":
            cur["connection"] = re.sub(r"\s*Type:\s*", " | ", re.sub(r"Name:\s*", " | SSID ", l))
        elif key == "IPv6 Address":
            cur["ipv6"].append(l)
        key = None if key not in ("IPv4 Address / Name",) else key
    return rows


def keyvals(path):
    ls = [l for l in lines(path) if l]
    out, i = [], 0
    while i < len(ls) - 1:
        if len(ls[i]) < 60 and not ls[i].endswith(":") and len(ls[i + 1]) < 200:
            out.append([ls[i], ls[i + 1]])
            i += 2
        else:
            i += 1
    return out


def main():
    d = sys.argv[1]
    res = {"devices": devices(d)}
    for p in ("sysinfo", "home", "broadbandstatistics", "lanstatistics"):
        f = os.path.join(d, p + ".txt")
        if os.path.exists(f):
            res[p] = keyvals(f)
    with open(os.path.join(d, "gateway.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    for r in res["devices"]:
        print("%-18s %-15s %-4s %-26s %-40s %s%s" % (r.get("mac"), r.get("ip", "-"), r.get("status"),
              r.get("name", ""), r.get("connection", ""), r.get("last_activity", ""),
              "  v6:" + ",".join(a for a in r["ipv6"] if not a.startswith("fe80")) if any(
                  not a.startswith("fe80") for a in r["ipv6"]) else ""))


if __name__ == "__main__":
    main()
