#!/usr/bin/env python3
"""Summarise nmap XML results per host and, with --baseline, show what changed between two scans.

  python scripts/netscan/compare-scans.py netscan/<date>/rescan/tcp-full-services.xml
  python scripts/netscan/compare-scans.py NEW.xml [NEW2.xml ...] --baseline OLD.xml [OLD2.xml ...]

Only ports nmap reports as open are compared. Reads files, sends nothing.
"""
import argparse
import xml.etree.ElementTree as ET


def load(paths):
    hosts = {}
    for path in paths:
        for h in ET.parse(path).getroot().iter("host"):
            ip = mac = vendor = None
            for a in h.findall("address"):
                if a.get("addrtype") == "ipv4":
                    ip = a.get("addr")
                elif a.get("addrtype") == "mac":
                    mac, vendor = a.get("addr"), a.get("vendor")
            if not ip:
                continue
            d = hosts.setdefault(ip, {"mac": None, "vendor": None, "os": None, "ports": {}})
            d["mac"], d["vendor"] = mac or d["mac"], vendor or d["vendor"]
            om = h.find("os/osmatch")
            if om is not None:
                d["os"] = "%s (%s%%)" % (om.get("name"), om.get("accuracy"))
            for p in h.iter("port"):
                st = p.find("state")
                if st is None or st.get("state") != "open":
                    continue
                key = "%s/%s" % (p.get("portid"), p.get("protocol"))
                s = p.find("service")
                desc = ""
                if s is not None:
                    desc = " ".join(x for x in (("ssl/" if s.get("tunnel") == "ssl" else "") + (s.get("name") or ""),
                                                s.get("product"), s.get("version"), s.get("extrainfo")) if x)
                if desc or key not in d["ports"]:
                    d["ports"][key] = desc
    return hosts


def portkey(k):
    n, proto = k.split("/")
    return (proto, int(n))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("new", nargs="+")
    ap.add_argument("--baseline", nargs="+")
    a = ap.parse_args()
    new = load(a.new)
    old = load(a.baseline) if a.baseline else None
    for ip in sorted(set(new) | set(old or {}), key=lambda i: tuple(int(x) for x in i.split("."))):
        n = new.get(ip)
        o = (old or {}).get(ip)
        ref = n or o
        print("\n%s  %s  %s" % (ip, ref["mac"] or "", ref["vendor"] or ""))
        if n and n["os"]:
            print("  OS guess: %s" % n["os"])
        if old is None:
            for k in sorted(n["ports"], key=portkey):
                print("    %-10s %s" % (k, n["ports"][k]))
            if not n["ports"]:
                print("    no open ports")
            continue
        if n is None:
            print("  not in the new scan (was: %s)" % (", ".join(sorted(o["ports"], key=portkey)) or "no open ports"))
            continue
        np, op = n["ports"], (o["ports"] if o else {})
        if o is None:
            print("  new host")
        for k in sorted(set(np) | set(op), key=portkey):
            mark = "  " if k in np and k in op else ("+ " if k in np else "- ")
            desc = np.get(k, op.get(k, ""))
            was = "   (was: %s)" % op[k] if k in np and k in op and op[k] != np[k] and op[k] else ""
            print("  %s%-10s %s%s" % (mark, k, desc, was))
        if not np and not op:
            print("    no open ports in either scan")
    if old is not None:
        print("\n+ opened since baseline, - closed since baseline")


if __name__ == "__main__":
    main()
