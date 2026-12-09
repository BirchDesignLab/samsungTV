#!/usr/bin/env python3
"""List, add or remove AdGuard Home custom blocking rules through its local API.

Run on the Linux machine (web UI on 127.0.0.1:3000, no login).
  python3 scripts/linux/adguard-rules.py                      # list
  python3 scripts/linux/adguard-rules.py --add '||example.com^'
  python3 scripts/linux/adguard-rules.py --remove '||example.com^'

History (why each rule exists):
  2026-12-09 trial: ||selfsigned.ueiwsp.com^ (HDMI device recognition),
  ||notice.samsungcloudsolution.com^ + ||noticecdn.samsungcloudsolution.com^
  (Smart Hub notices/promos), ||api.samsungconsent.com^ (consent sync; may
  bring back consent prompts). Not blocked on purpose: osb-*/gpm under
  samsungqbe.com (app store / connectivity check per user reports).
"""
import argparse
import json
import urllib.request

BASE = "http://127.0.0.1:3000/control/filtering"


def rules():
    with urllib.request.urlopen(BASE + "/status", timeout=10) as r:
        return json.load(r).get("user_rules") or []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--add", action="append", default=[])
    ap.add_argument("--remove", action="append", default=[])
    a = ap.parse_args()
    cur = rules()
    new = [r for r in cur if r not in a.remove] + [r for r in a.add if r not in cur]
    if new != cur:
        req = urllib.request.Request(BASE + "/set_rules", method="POST",
                                     data=json.dumps({"rules": new}).encode(),
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=10).read()
        cur = rules()
    print("\n".join(cur))


if __name__ == "__main__":
    main()
