#!/usr/bin/env python3
"""Save the AT&T gateway's status pages (plain GETs, no login, no form posts) as .html + readable .txt.

  python scripts/netscan/gateway-pages.py --gw 192.168.1.254 --out netscan/<date>/raw/gateway [page ...]

Default pages are the status ones. Pages that restart/reset/update the gateway are refused.
A page that answers with the access-code prompt is saved as-is and flagged; no code is ever sent.
"""
import argparse
import html
import ipaddress
import os
import re
import urllib.request

DEFAULT = ["home", "sysinfo", "devices", "broadbandstatistics", "lanstatistics"]
REFUSED = re.compile(r"restart|reset|reboot|update|upgrade|default|login", re.I)


def to_text(page):
    t = re.sub(r"(?is)<(script|style|head).*?</\1>", "", page)
    t = re.sub(r"(?i)</(tr|h1|h2|h3|p|div|li|table)>", "\n", t)
    t = re.sub(r"(?i)</(td|th)>", " | ", t)
    t = html.unescape(re.sub(r"<[^>]+>", "", t))
    t = re.sub(r"[ \t\r\xa0]+", " ", t)
    return re.sub(r"\n\s*\n+", "\n", t).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gw", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("pages", nargs="*", default=DEFAULT)
    a = ap.parse_args()
    if not ipaddress.ip_address(a.gw).is_private:
        raise SystemExit("gateway must be a private address")
    os.makedirs(a.out, exist_ok=True)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for p in a.pages:
        if REFUSED.search(p):
            print("%-22s refused (not a status page)" % p)
            continue
        url = "http://%s/cgi-bin/%s.ha" % (a.gw, p)
        try:
            with opener.open(url, timeout=15) as r:
                body = r.read(600000).decode("utf-8", "replace")
                code = r.status
        except Exception as e:
            print("%-22s ERR %s" % (p, str(e)[:80]))
            continue
        locked = bool(re.search(r'name="password"|Device Access Code', body)) and "nonce" in body and len(body) < 9000
        with open(os.path.join(a.out, p + ".html"), "w", encoding="utf-8") as f:
            f.write(body)
        with open(os.path.join(a.out, p + ".txt"), "w", encoding="utf-8") as f:
            f.write(to_text(body))
        print("%-22s %s %6d bytes%s" % (p, code, len(body), "  [asks for access code]" if locked else ""))


if __name__ == "__main__":
    main()
