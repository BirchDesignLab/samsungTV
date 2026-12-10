"""Companion: the always-on half of Home.

Runs next to the DNS filter (AdGuard Home). One process:
  - polls the DNS log every POLL_SECONDS into the archive (<data>/YYYY-MM.ndjson)
  - rebuilds each device's public dataset (<data>/public/<slug>.json) and a live summary
  - re-opens Home when a TV turns on (per device, opt-in)
  - serves the TV: /api/summary, /api/stats, /api/launch, /api/media + /stream/
  - serves the story page at /story/ and Home's files at / (for a browser)

  python -m companion [--data DIR] [--adguard URL] [--port 8787] [--media DIR]

Every flag has an env twin (COMPANION_DATA, ADGUARD_URL, ...) for Docker.
<data>/devices.json, one entry per TV:
  {"samsung": {"client": "<TV LAN IP>", "label": "Samsung RU7100 (2019)",
               "watch": "xvvl3S1bvH.TizenBrewStandalone"}}
"watch" is optional: the app to open when that TV turns on. "watch_keys" (default
["KEY_ENTER"]) are pressed if Home doesn't call in after TizenBrew opens; [] disables.
<data>/categories.override.json (optional) adds or overrides suffix categories.
<data>/tv-token.txt holds the TV remote token (written on first pairing).
"""
import argparse
import json
import mimetypes
import os
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from companion import archive, dataset, tv

REPO = Path(__file__).resolve().parent.parent
VIDEO_EXT = {".mp4", ".m4v", ".mkv", ".mov", ".webm", ".avi", ".ts"}


class State:
    def __init__(self, a):
        self.data = os.path.expanduser(a.data)
        self.media = Path(a.media)
        self.shell = Path(a.shell)
        self.story = self.shell / "mockups" / "analytics" / "v3" / "hallmark"
        self.token = os.path.join(self.data, "tv-token.txt")
        self.source = archive.AdGuard(a.adguard)
        self.poll_seconds = a.poll
        self.lock = threading.Lock()
        self.summaries = {}
        self.last_poll = None
        self.last_error = None

    def devices(self):
        with open(os.path.join(self.data, "devices.json"), encoding="utf-8") as f:
            return json.load(f)

    def device_ip(self, slug=None):
        devs = self.devices()
        dev = devs.get(slug) if slug else next(iter(devs.values()), None)
        return dev["client"] if dev else None

    def poll_once(self):
        added = archive.pull(self.data, self.source)
        cats, categorize = dataset.load_categories(
            override=os.path.join(self.data, "categories.override.json"))
        sums = dataset.rebuild(self.data, self.devices(), cats, categorize)
        with self.lock:
            self.summaries = sums
            self.last_poll = time.time()
            self.last_error = None
        return added

    def poller(self):
        while True:
            t0 = time.time()
            try:
                added = self.poll_once()
                tv.log(f"poll: +{added} entries, datasets rebuilt in {time.time() - t0:.1f}s")
            except Exception as e:
                with self.lock:
                    self.last_error = f"{type(e).__name__}: {e}"
                tv.log(f"poll failed: {self.last_error}")
            time.sleep(self.poll_seconds)


S = None   # set in main()


def media_target(rel):
    root = S.media.resolve()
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
        root = root.resolve()
        target = (root / rel).resolve()
        if root not in target.parents and target != root:
            return self.send(403, b"forbidden", "text/plain")
        if target.is_dir():
            target = target / "index.html"
        if not target.is_file():
            return self.send(404, b"not found", "text/plain")
        ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype.endswith("javascript"):
            ctype += "; charset=utf-8"
        self.send(200, target.read_bytes(), ctype, cache)

    def public(self, slug):
        path = os.path.join(S.data, "public", os.path.basename(slug) + ".json")
        return open(path, "rb").read() if os.path.isfile(path) else None

    def stream(self, rel):
        """One video, honouring Range so the TV can seek."""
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
            pass   # the TV seeks by dropping the connection

    def do_GET(self):
        tv.seen(self.client_address[0])
        path, _, query = self.path.partition("?")
        path = urllib.parse.unquote(path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(query).items()}
        if path == "/healthz":
            with S.lock:
                return self.json({"ok": S.last_error is None and S.last_poll is not None,
                                  "last_poll": S.last_poll, "error": S.last_error})
        if path == "/api/devices":
            return self.json({k: {"label": v.get("label", k)} for k, v in S.devices().items()})
        if path == "/api/summary":
            with S.lock:
                sums = dict(S.summaries)
            slug = q.get("device") or next(iter(sums), None)
            return self.json(sums[slug]) if slug in sums else self.json({"error": "no data yet"}, 503)
        if path.startswith("/api/dataset/") and path.endswith(".json"):
            body = self.public(path[len("/api/dataset/"):-5])
            return self.send(200, body, "application/json") if body else self.json({"error": "not found"}, 404)
        if path == "/data.js":   # the story page loads ../../data.js
            slug = q.get("device") or next(iter(S.devices()), "")
            body = self.public(slug)
            return self.send(200, b"window.TV=" + body + b";" if body else b"window.TV=null;",
                             "application/javascript; charset=utf-8")
        if path == "/api/stats":
            try:
                return self.json(S.source.stats())
            except Exception:
                return self.json({"blocked": None, "queries": None})
        if path == "/api/media":
            listing = media_list(q.get("path", ""))
            return self.json(listing) if listing is not None else self.json({"error": "not found"}, 404)
        if path.startswith("/stream/"):
            return self.stream(path[8:])
        if path == "/story":
            self.send_response(301)
            self.send_header("Location", "/story/")
            self.end_headers()
            return
        if path.startswith("/story/"):
            return self.file(S.story, path[7:])
        return self.file(S.shell, path.lstrip("/"))

    def do_POST(self):
        if self.path.split("?", 1)[0] != "/api/launch":
            return self.send(404, b"not found", "text/plain")
        try:
            body = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length") or 0), 65536)))
            ip = S.device_ip(body.get("device"))
            ok, detail = tv.launch(ip, S.token, str(body.get("id") or ""), str(body.get("tizenId") or ""),
                                   str(body.get("payload") or ""))
            self.json({"ok": ok, "detail": detail})
        except Exception as e:
            self.json({"ok": False, "detail": f"{type(e).__name__}: {e}"})


def main():
    env = os.environ.get
    ap = argparse.ArgumentParser(prog="companion")
    ap.add_argument("--data", default=env("COMPANION_DATA", "~/tv-analytics"))
    ap.add_argument("--adguard", default=env("ADGUARD_URL", "http://127.0.0.1:3000"))
    ap.add_argument("--host", default=env("HOST", "0.0.0.0"))
    ap.add_argument("--port", type=int, default=int(env("PORT", "8787")))
    ap.add_argument("--media", default=env("MEDIA_DIR", str(Path.home() / "Videos")))
    ap.add_argument("--shell", default=env("SHELL_DIR", str(REPO / "shell")))
    ap.add_argument("--poll", type=int, default=int(env("POLL_SECONDS", "600")))
    ap.add_argument("--no-watch", action="store_true", default=env("NO_WATCH") == "1")
    ap.add_argument("--once", action="store_true", help="poll + rebuild once, print summaries, exit")
    a = ap.parse_args()

    global S
    S = State(a)
    if a.once:
        S.poll_once()
        print(json.dumps(S.summaries, indent=1))
        return
    threading.Thread(target=S.poller, daemon=True).start()
    if not a.no_watch:
        for slug, dev in S.devices().items():
            if dev.get("watch"):
                threading.Thread(target=tv.watcher, args=(dev["client"], dev["watch"]), daemon=True,
                                 kwargs={"token_file": S.token, "nudge_keys": dev.get("watch_keys", ["KEY_ENTER"])}).start()
    tv.log(f"companion on http://{a.host}:{a.port}  data {S.data}  dns {a.adguard}  media {S.media}")
    ThreadingHTTPServer((a.host, a.port), Handler).serve_forever()
