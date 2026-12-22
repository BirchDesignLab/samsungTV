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
"watch" is optional: the app to open when that TV turns on.
<data>/categories.override.json (optional) adds or overrides suffix categories.
<data>/tv-token.txt holds the TV remote token (written on first pairing).
"""
import argparse
import datetime as dt
import functools
import json
import mimetypes
import os
import re
import subprocess
import threading
import time
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from companion import archive, dataset, tv, weather

REPO = Path(__file__).resolve().parent.parent
VIDEO_EXT = {".mp4", ".m4v", ".mkv", ".mov", ".webm", ".avi", ".ts"}
PREVIEW_LOCK = threading.Lock()


class State:
    def __init__(self, a):
        self.data = os.path.expanduser(a.data)
        self.media = Path(a.media)
        self.media_device = os.environ.get("MEDIA_DEVICE", "samsung")
        self.shell = Path(a.shell)
        self.story = self.shell / "mockups" / "analytics" / "v3" / "hallmark"
        self.token = os.path.join(self.data, "tv-token.txt")
        self.source = archive.AdGuard(a.adguard)
        self.weather = weather.Weather(self.data)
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

    def summary(self, slug, address):
        devices = self.devices()
        if not slug:
            slug = next((k for k, v in devices.items() if v["client"] == address),
                        "samsung" if "samsung" in devices else next(iter(devices), None))
        with self.lock:
            s = self.summaries.get(slug)
        if not s or slug not in devices:
            return None
        day = dt.date.today().isoformat()
        if s["day"] != day:
            # The first poll of the new day can still be minutes away.
            return dict(s, day=day, today={"queries": 0, "blocked": 0})
        return s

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
            now = dt.datetime.now()
            midnight = dt.datetime.combine(now.date() + dt.timedelta(days=1), dt.time())
            time.sleep(min(self.poll_seconds, (midnight - now).total_seconds() + 1))


S = None   # set in main()


def media_target(rel):
    if "\0" in rel or any(part.startswith(".") for part in Path(rel).parts):
        return None
    root = S.media.resolve()
    target = (root / rel.strip("/")).resolve()
    return target if target == root or root in target.parents else None


def media_list(rel):
    target = media_target(rel)
    if target is None or not target.is_dir():
        return None
    dirs, files = [], []
    for e in sorted(target.iterdir(), key=lambda e: e.name.lower()):
        if e.name.startswith(".") or e.is_symlink():
            continue
        if e.is_dir():
            dirs.append(e.name)
        elif e.suffix.lower() in VIDEO_EXT and e.is_file():
            files.append({"name": e.name, "size": e.stat().st_size})
    return {"path": rel.strip("/"), "dirs": dirs, "files": files}


@functools.lru_cache(maxsize=32)
def thumbnail(path, modified):
    """Small, RAM-only previews. Decode one frame on Linux, never on the TV."""
    try:
        result = subprocess.run([
            "ffmpeg", "-nostdin", "-loglevel", "error", "-threads", "1",
            "-protocol_whitelist", "file,pipe", "-i", str(path), "-frames:v", "1",
            "-vf", "scale=768:432:force_original_aspect_ratio=decrease", "-threads", "1",
            "-f", "image2pipe", "-vcodec", "mjpeg", "-q:v", "4", "-"
        ], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=6, check=True)
        return result.stdout
    except (OSError, subprocess.SubprocessError):
        return None


def byte_range(header, size):
    if not header:
        return 0, size - 1
    match = re.fullmatch(r"bytes=(\d*)-(\d*)", header)
    if not match or not any(match.groups()):
        raise ValueError
    a, b = match.groups()
    start = int(a) if a else max(0, size - int(b))
    end = min(size - 1, int(b)) if a and b else size - 1
    if start > end:
        raise ValueError
    return start, end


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
        if self.command != "HEAD":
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
        if not target.is_file() or target.name.lower() == "config.local.js":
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
        rng = self.headers.get("Range", "")
        try:
            start, end = byte_range(rng, size)
        except ValueError:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.end_headers()
            return
        self.send_response(206 if rng else 200)
        self.send_header("Content-Type", "video/mp2t" if target.suffix.lower() == ".ts" else
                         mimetypes.guess_type(target.name)[0] or "video/mp4")
        self.send_header("Cache-Control", "private, no-store")
        self.send_header("Content-Length", str(end - start + 1))
        self.send_header("Accept-Ranges", "bytes")
        if rng:
            self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        if self.command == "HEAD":
            return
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

    def do_HEAD(self):
        if self.path.startswith("/stream/"):
            return self.do_GET()
        self.send_error(405)

    def media_allowed(self):
        # Also reject requests made by unrelated web pages on an allowed client.
        origin = self.headers.get("Origin")
        if origin and origin not in ("null", "http://127.0.0.1:8081", "http://" + self.headers.get("Host", "")):
            return False
        if self.client_address[0] in ("127.0.0.1", "::1"):
            return True
        return bool(S.media_device) and self.client_address[0] == S.device_ip(S.media_device)

    def do_GET(self):
        path, _, query = self.path.partition("?")
        path = urllib.parse.unquote(path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(query).items()}
        if path == "/healthz":
            with S.lock:
                return self.json({"ok": S.last_error is None and S.last_poll is not None,
                                  "last_poll": S.last_poll, "error": S.last_error})
        if path == "/api/devices":
            return self.json({k: {"label": v.get("label", k)} for k, v in S.devices().items()})
        if path in ("/api/summary", "/api/stats"):
            summary = S.summary(q.get("device"), self.client_address[0])
            if not summary:
                return self.json({"error": "no data yet"}, 503)
            # The old Home module still asks for /api/stats.
            return self.json(summary if path == "/api/summary" else summary["today"])
        if path.startswith("/api/weather/"):
            kind = path[len("/api/weather/"):]
            if kind not in weather.TTL:
                return self.json({"error": "not found"}, 404)
            try:
                value = S.weather.get(kind)
            except weather.NotConfigured:
                return self.json({"error": "location not configured"}, 503)
            except Exception:
                # HTTP exceptions may contain coordinates. Keep these private.
                return self.json({"error": "weather unavailable"}, 502)
            if kind in weather.IMAGE_TYPES:
                return self.send(200, value, weather.IMAGE_TYPES[kind])
            return self.json(value)
        if path.startswith("/api/dataset/") and path.endswith(".json"):
            body = self.public(path[len("/api/dataset/"):-5])
            return self.send(200, body, "application/json") if body else self.json({"error": "not found"}, 404)
        if path == "/data.js":   # the story page loads ../../data.js
            slug = q.get("device") or next(iter(S.devices()), "")
            body = self.public(slug)
            return self.send(200, b"window.TV=" + body + b";" if body else b"window.TV=null;",
                             "application/javascript; charset=utf-8")
        if path == "/api/media" or path.startswith(("/stream/", "/preview/")):
            if not self.media_allowed():
                return self.json({"error": "media restricted to the configured TV"}, 403)
        if path == "/api/media":
            listing = media_list(q.get("path", ""))
            return self.json(listing) if listing is not None else self.json({"error": "not found"}, 404)
        if path.startswith("/stream/"):
            return self.stream(path[8:])
        if path.startswith("/preview/"):
            target = media_target(path[9:])
            if target and target.is_file() and target.suffix.lower() in VIDEO_EXT:
                with PREVIEW_LOCK:
                    jpeg = thumbnail(target, target.stat().st_mtime_ns)
                if jpeg:
                    return self.send(200, jpeg, "image/jpeg")
            return self.send(404, b"no preview", "text/plain")
        if path == "/story":
            self.send_response(301)
            self.send_header("Location", "/story/")
            self.end_headers()
            return
        if path.startswith("/story/"):
            return self.file(S.story, path[7:])
        return self.file(S.shell, path.lstrip("/"))

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/media/launch":
            # Only the configured media TV can be targeted, even from a Local frame.
            if not self.media_allowed():
                return self.json({"ok": False}, 403)
            ip = S.device_ip(S.media_device) if S.media_device else None
            return self.json({"ok": bool(ip) and tv.open_jellyfin(ip)})
        if path != "/api/launch":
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
                threading.Thread(target=tv.watcher, args=(dev["client"], dev["watch"]), daemon=True).start()
    tv.log(f"companion on http://{a.host}:{a.port}  data {S.data}  dns {a.adguard}  media {S.media}")
    ThreadingHTTPServer((a.host, a.port), Handler).serve_forever()
