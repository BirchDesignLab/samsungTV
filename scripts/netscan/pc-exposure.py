#!/usr/bin/env python3
"""Which of this PC's listening ports can the LAN actually reach?

Joins pc-listeners.csv with pc-firewall-inbound.csv (both from pc-firewall-rules.ps1) and writes pc-exposure.json.
A listener counts as reachable when it is bound to a non-loopback address and an enabled inbound allow rule on the
LAN adapter's profile matches its program (or any program) and its port (or any port).

  python scripts/netscan/pc-exposure.py netscan/<date>/raw
"""
import csv
import json
import os
import sys

d = sys.argv[1]
rules = [r for r in csv.DictReader(open(os.path.join(d, "pc-firewall-inbound.csv"), encoding="utf-8-sig"))
         if r["OnLan"] == "True"]
listeners = list(csv.DictReader(open(os.path.join(d, "pc-listeners.csv"), encoding="utf-8-sig")))

SYSTEM_SVC = {"135": "RPC endpoint mapper", "139": "NetBIOS session (SMB)", "445": "SMB file sharing",
              "5357": "WSD (network discovery)", "7680": "Delivery Optimization", "5040": "CDP (nearby sharing)",
              "137": "NetBIOS name", "138": "NetBIOS datagram", "1900": "SSDP discovery", "3702": "WS-Discovery",
              "5353": "mDNS", "5355": "LLMNR", "500": "IKE", "4500": "IPsec NAT-T", "2177": "qWAVE", "5050": "CDP"}


def port_match(spec, port):
    if spec in ("", "*"):
        return True
    for part in spec.split(","):
        part = part.strip()
        if "-" in part:
            a, b = part.split("-", 1)
            if a.isdigit() and b.isdigit() and int(a) <= int(port) <= int(b):
                return True
        elif part == port:
            return True
    return False


out = []
seen = set()
for l in listeners:
    addr = l["Addr"]
    if addr.startswith("127.") or addr == "::1":
        scope = "loopback"
    elif addr in ("0.0.0.0", "::") or addr.startswith("192.168."):
        scope = "lan"
    else:
        scope = "other-interface"
    key = (l["Proto"], l["Port"], l["Proc"], scope)
    if key in seen:
        continue
    seen.add(key)
    exe = os.path.basename(l["Path"] or "").lower()
    hits = []
    for r in rules:
        if r["Proto"] not in (l["Proto"], "Any"):
            continue
        if not port_match(r["LPorts"], l["Port"]):
            continue
        app = os.path.basename(r["App"] or "").lower()
        if app and app not in (exe, l["Proc"].lower() + ".exe"):
            if not (app == "system" and l["Proc"] == "System"):
                continue
        if not app and r["Store"] == "True":
            continue
        if not app and r["LPorts"] in ("", "*") and not r["Service"]:
            continue
        hits.append({"rule": r["Name"][:70], "remote": r["Remote"], "ports": r["LPorts"] or "*", "app": app,
                     "service": r["Service"]})
    out.append({"proto": l["Proto"], "port": int(l["Port"]), "proc": l["Proc"], "scope": scope,
                "what": SYSTEM_SVC.get(l["Port"], ""), "allowed_by": hits})

out.sort(key=lambda x: (x["scope"], x["proto"], x["port"]))
json.dump(out, open(os.path.join(d, "pc-exposure.json"), "w", encoding="utf-8"), indent=1)
for o in out:
    if o["scope"] != "lan" or (o["proto"] == "UDP" and o["port"] > 30000 and not o["allowed_by"]):
        continue
    rl = "; ".join("%s [from %s]" % (h["rule"], h["remote"]) for h in o["allowed_by"][:3]) or "-- no matching allow rule (blocked)"
    print("%-3s %-6d %-22s %s" % (o["proto"], o["port"], o["proc"], rl))

print("\nRules on the LAN profile that open a fixed port to any remote address, with no program restriction:")
for r in rules:
    if not r["App"] and r["Store"] != "True" and r["LPorts"] not in ("", "*") and r["Remote"] == "*" and r["Proto"] in ("TCP", "UDP"):
        print("  %-60s %s %s  svc=%s" % (r["Name"][:60], r["Proto"], r["LPorts"], r["Service"]))
print("\nThird-party programs with an 'any port, any remote address' allow rule on the LAN profile:")
progs = sorted({os.path.basename(r["App"]) for r in rules if r["App"] and r["LPorts"] in ("", "*") and r["Remote"] == "*"
                and "\\windows\\" not in r["App"].lower()})
print("  " + ", ".join(progs))
