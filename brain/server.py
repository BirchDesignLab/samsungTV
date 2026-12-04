"""The shell's helper ("brain"): serves the shell, the TV's feed and artwork,
the DNS filter's block count, and opens apps on the TV when asked.

    python brain/server.py [--host 127.0.0.1] [--port 8787] [--tv 192.168.1.77]

Default bind is this PC only. The TV needs --host 192.168.1.88 (plus a
firewall rule) once the shell runs on it. Needs `websocket-client` for the
feed refresh and deep-link launches; everything else is standard library.
"""
import argparse
import json
import mimetypes
import sys
import threading
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
SHELL = HERE.parent / "shell"
CACHE = HERE / "cache"
ADGUARD = "http://127.0.0.1:3000/control/stats"
REFRESH_SECONDS = 600
TV_IP = "192.168.1.77"


def adguard_stats():
    try:
        with urllib.request.urlopen(ADGUARD, timeout=2) as r:
            s = json.loads(r.read())
        return {"blocked": s.get("num_blocked_filtering"), "queries": s.get("num_dns_queries")}
    except Exception:
        return {"blocked": None, "queries": None}


def refresher():
    """Keep the cached feed fresh. If the TV is off, the last feed stays."""
    from feed import refresh
    while True:
        try:
            refresh(TV_IP)
        except Exception as e:
            print(f"feed refresh skipped: {type(e).__name__}: {e}", flush=True)
        time.sleep(REFRESH_SECONDS)


def launch(store_id, tizen_id, payload):
    """Open an app on the TV through its LAN API. Returns (ok, detail)."""
    if not payload and store_id.isdigit():
        req = urllib.request.Request(f"http://{TV_IP}:8001/api/v2/applications/{store_id}", method="POST")
        with urllib.request.urlopen(req, timeout=8) as r:
            return r.status == 200, f"REST {r.status}"
    from feed import TV
    tv = TV(TV_IP)
    try:
        data = {"appId": tizen_id or store_id, "action_type": "DEEP_LINK" if payload else "NATIVE_LAUNCH"}
        if payload:
            data["metaTag"] = payload
        tv.emit("ed.apps.launch", data)
        time.sleep(0.4)  # let the TV read it before the socket closes
    finally:
        tv.close()
    return True, "sent " + data["action_type"]


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def send(self, status, body, ctype, cache="no-store"):
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Cache-Control", cache)
        self.end_headers()
        self.wfile.write(body)

    def json(self, obj, status=200):
        self.send(status, json.dumps(obj).encode(), "application/json")

    def file(self, root, rel, cache="no-store"):
        target = (root / rel).resolve()
        if root.resolve() not in target.parents and target != root.resolve():
            return self.send(403, b"forbidden", "text/plain")
        if target.is_dir():
            target = target / "index.html"
        if not target.is_file():
            return self.send(404, b"not found", "text/plain")
        ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype.endswith("javascript"):
            ctype += "; charset=utf-8"
        self.send(200, target.read_bytes(), ctype, cache)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/feed":
            return self.file(CACHE, "feed.json")
        if path == "/api/stats":
            return self.json(adguard_stats())
        if path.startswith("/img/"):
            return self.file(CACHE / "img", path[5:], cache="max-age=86400")
        return self.file(SHELL, path.lstrip("/"))

    def do_POST(self):
        if self.path.split("?", 1)[0] != "/api/launch":
            return self.send(404, b"not found", "text/plain")
        try:
            body = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 65536)))
            ok, detail = launch(str(body.get("id") or ""), str(body.get("tizenId") or ""),
                                str(body.get("payload") or ""))
            self.json({"ok": ok, "detail": detail})
        except Exception as e:
            self.json({"ok": False, "detail": f"{type(e).__name__}: {e}"})


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--host", default="127.0.0.1")
    ap.add_argument("--port", type=int, default=8787)
    ap.add_argument("--tv", default=TV_IP)
    a = ap.parse_args()
    TV_IP = a.tv
    threading.Thread(target=refresher, daemon=True).start()
    print(f"brain on http://{a.host}:{a.port}  (TV {TV_IP})", flush=True)
    ThreadingHTTPServer((a.host, a.port), Handler).serve_forever()
