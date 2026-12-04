#!/usr/bin/env python3
"""Build the self-contained interactive network map from an inventory file.

  python scripts/netscan/build-map.py netscan/<date>/inventory.json netscan/<date>/network-map.html

The output is one HTML file with the data inlined: no CDN, no fonts, no network requests when opened.
inventory.json holds: title, subtitle, summary, lanes, nodes (with ports + findings), overlays, overlayTypes, fixes.
"""
import json
import os
import sys

SEV = {"critical", "high", "medium", "low", "good"}


def main():
    src, dst = sys.argv[1], sys.argv[2]
    with open(src, encoding="utf-8") as f:
        data = json.load(f)
    ids = {n["id"] for n in data["nodes"]}
    lanes = {l["id"] for l in data["lanes"]}
    for n in data["nodes"]:
        if n["id"] not in ("internet", "gw") and n.get("lane") not in lanes:
            sys.exit("node %s has no valid lane" % n["id"])
        for fnd in n.get("findings", []):
            if fnd["sev"] not in SEV:
                sys.exit("node %s: bad severity %r" % (n["id"], fnd["sev"]))
    for o in data["overlays"]:
        if o["from"] not in ids or o["to"] not in ids or o["type"] not in data["overlayTypes"]:
            sys.exit("bad overlay %r" % o)
    tpl = os.path.join(os.path.dirname(os.path.abspath(__file__)), "map-template.html")
    with open(tpl, encoding="utf-8") as f:
        html = f.read()
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    with open(dst, "w", encoding="utf-8") as f:
        f.write(html.replace("/*__DATA__*/", blob))
    print("%s: %d devices, %d findings, %d bytes" % (dst, len(data["nodes"]) - 1,
          sum(len(n.get("findings", [])) for n in data["nodes"]), os.path.getsize(dst)))


if __name__ == "__main__":
    main()
