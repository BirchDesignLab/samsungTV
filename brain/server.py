"""The shell's helper ("brain"): serves the shell, the TV's feed and artwork,
the DNS filter's block count, and opens apps on the TV when asked.

    python brain/server.py [--host 127.0.0.1] [--port 8787] [--tv 192.168.1.77]
    python brain/server.py --pair        # once per machine: TV shows Allow
    python brain/server.py --watch       # also open Home when the TV turns on
                           [--media D:/Videos]

--media is the one folder whose videos the TV's Media page may list and play
(default: your Videos folder). Nothing outside it is served.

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
import urllib.parse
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
MEDIA = Path.home() / "Videos"
VIDEO_EXT = {".mp4", ".m4v", ".mkv", ".mov", ".webm", ".avi", ".ts"}


def media_target(rel):
    """Resolve a path under MEDIA; None if it escapes the folder."""
    root = MEDIA.resolve()
    target = (root / rel.strip("/")).resolve()
    return target if target == root or root in target.parents else None


def media_list(rel):
    target = media_target(rel)
    if target is None or not target.is_dir():
        return None
    dirs, files = [], []
    for e in sorted(target.iterdir(), key=lambda e: e.name.lower()):
        if e.name.startswith("."):
            continue
        if e.is_dir():
            dirs.append(e.name)
        elif e.suffix.lower() in VIDEO_EXT:
            files.append({"name": e.name, "size": e.stat().st_size})
    return {"path": rel.strip("/"), "dirs": dirs, "files": files}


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


def tv_power():
    """'on', 'standby' or None (no answer: off or deep standby)."""
    try:
        with urllib.request.urlopen(f"http://{TV_IP}:8001/api/v2/", timeout=2) as r:
            return json.loads(r.read()).get("device", {}).get("PowerState") or "on"
    except Exception:
        return None


def watcher(app_id):
    """When the TV comes on, open app_id (TizenBrew, which autolaunches Home).

    Only on a transition to 'on': a TV that is already on when the helper
    starts is left alone, and so is whatever the owner opens afterwards.
    """
    prev = tv_power()
    print(f"watch: TV is {prev or 'off'}; will open {app_id} when it turns on", flush=True)
    while True:
        time.sleep(3)
        cur = tv_power()
        if cur == "on" and prev != "on":
            open_until_visible(app_id)
        prev = cur


def app_visible(app_id):
    """True/False from the TV's app status, None if the TV won't say."""
    try:
        with urllib.request.urlopen(f"http://{TV_IP}:8001/api/v2/applications/{app_id}", timeout=4) as r:
            v = json.loads(r.read()).get("visible")
        return None if v is None else bool(v)
    except Exception:
        return None


def open_until_visible(app_id, budget=90):
    """Open app_id, then keep checking it is in front.

    At power-on the TV accepts the open (HTTP 200) while still starting up,
    then its own startup screen takes the front and the app ends up hidden.
    So re-open until the TV reports it visible and it stays that way.
    """
    end = time.time() + budget
    opens = 0
    time.sleep(4)
    while time.time() < end:
        if tv_power() != "on":
            print("watch: TV went off again; stop", flush=True)
            return
        try:
            req = urllib.request.Request(f"http://{TV_IP}:8001/api/v2/applications/{app_id}", method="POST")
            with urllib.request.urlopen(req, timeout=10) as r:
                opens += 1
                status = r.status
        except Exception as e:
            print(f"watch: open failed: {type(e).__name__}: {e}", flush=True)
            time.sleep(4)
            continue
        # Visible now and still visible a bit later = it won the front.
        time.sleep(5)
        v1 = app_visible(app_id)
        time.sleep(5)
        v2 = app_visible(app_id)
        print(f"watch: open #{opens} (HTTP {status}), visible {v1} then {v2}", flush=True)
        if v1 and v2:
            return
        if v1 is None and v2 is None and opens >= 3:
            return  # TV won't report visibility; three opens is the best we can do
    print(f"watch: gave up after {opens} opens; app not in front", flush=True)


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
        if not target.is_file() or target.name.lower() == "config.local.js":
            return self.send(404, b"not found", "text/plain")
        ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype.endswith("javascript"):
            ctype += "; charset=utf-8"
        self.send(200, target.read_bytes(), ctype, cache)

    def media(self, rel):
        """Stream one video, honouring Range so the TV can seek."""
        target = media_target(rel)
        if target is None or not target.is_file() or target.suffix.lower() not in VIDEO_EXT:
            return self.send(404, b"not found", "text/plain")
        size = target.stat().st_size
        start, end = 0, size - 1
        rng = self.headers.get("Range", "")
        if rng.startswith("bytes="):
            a, _, b = rng[6:].split(",")[0].partition("-")
            if a:
                start = int(a)
                end = min(int(b), end) if b else end
            elif b:
                start = max(0, size - int(b))
            if start > end or start >= size:
                self.send_response(416)
                self.send_header("Content-Range", f"bytes */{size}")
                self.end_headers()
                return
        self.send_response(206 if rng else 200)
        self.send_header("Content-Type", mimetypes.guess_type(target.name)[0] or "video/mp4")
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Accept-Ranges", "bytes")
        if rng:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        left = end - start + 1
        try:
            with target.open("rb") as f:
                f.seek(start)
                while left > 0:
                    chunk = f.read(min(262144, left))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    left -= len(chunk)
        except (BrokenPipeError, ConnectionError):
            pass  # the TV seeks by dropping the connection

    def do_GET(self):
        path, _, query = self.path.partition("?")
        path = urllib.parse.unquote(path)
        if path == "/api/media":
            rel = urllib.parse.parse_qs(query).get("path", [""])[0]
            listing = media_list(rel)
            return self.json(listing) if listing is not None else self.json({"error": "not found"}, 404)
        if path.startswith("/stream/"):   # not /media/: that is the shell's page folder
            return self.media(path[8:])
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
    ap.add_argument("--media", default=str(MEDIA), help="folder of videos the TV may play")
    ap.add_argument("--feed", action="store_true", help="also refresh the TV's picks feed (old, no longer shown)")
    ap.add_argument("--watch", nargs="?", const="xvvl3S1bvH.TizenBrewStandalone", default="",
                    help="open this app when the TV turns on (default: TizenBrew, which autolaunches Home)")
    ap.add_argument("--pair", action="store_true", help="pair with the TV (press Allow on it), save the token, exit")
    a = ap.parse_args()
    TV_IP = a.tv
    MEDIA = Path(a.media)
    if a.pair:
        from feed import TV
        print("Connecting to the TV: press ALLOW on its screen if it asks (60 s)...", flush=True)
        TV(TV_IP).close()
        print("paired; token saved in secrets/tv-token.txt")
        sys.exit(0)
    if a.watch:
        threading.Thread(target=watcher, args=(a.watch,), daemon=True).start()
    if a.feed:
        threading.Thread(target=refresher, daemon=True).start()
    print(f"brain on http://{a.host}:{a.port}  (TV {TV_IP}, media {MEDIA})", flush=True)
    ThreadingHTTPServer((a.host, a.port), Handler).serve_forever()
