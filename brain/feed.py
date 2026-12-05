"""Pull the TV's own home feed (apps + per-service picks + artwork) over the
LAN API and normalize it for the shell. Read-only on the TV.

Run directly to refresh the cache:
    python brain/feed.py [--ip 192.168.1.77]
Writes brain/cache/feed.json and brain/cache/img/*.
"""
import argparse
import base64
import json
import re
import ssl
import struct
import time
import warnings
from pathlib import Path

import websocket  # websocket-client

ROOT = Path(__file__).resolve().parent.parent
CACHE = Path(__file__).resolve().parent / "cache"
CLIENT_NAME = "PC backup (Claude)"  # must match the paired name or the TV re-prompts

# Store ID -> Tizen app ID (from backup/2026-11-16/sdb-applist.txt). The store ID
# is what the LAN API launches; the Tizen ID is what an app on the TV launches.
TIZEN_IDS = {
    "111299001912": "9Ur5IzDKqV.TizenYouTube",
    "3201907018807": "org.tizen.netflix-app",
    "3202301029760": "5b8c3eb16b.BeamCTVDev",
    "3201512006785": "evKhCgZelL.AmazonIgnitionLauncher2",
    "3201606009684": "rJeHak5zRg.Spotify",
    "3202305030991": "909RO3Uxsp.Rumble",
    "3201504001965": "3KA0pm7a7V.TubiTV",
    "3202102022871": "OK2Rdkjmsi.IMDbTV",
    "org.tizen.browser": "org.tizen.browser",
}
# Shown on the shell, in this order. Everything else on the TV is left out on purpose.
SHOW_APPS = ["3201907018807", "111299001912", "3202301029760", "3201512006785",
             "3201606009684", "3201504001965", "3202102022871", "3202305030991",
             "org.tizen.browser"]
SKIP_FEEDS = {"Universal Guide"}  # Samsung's aggregator: ad row, rent/buy upsell


def image_info(b):
    if b[:8] == b"\x89PNG\r\n\x1a\n":
        return "png", struct.unpack(">II", b[16:24])
    if b[:2] == b"\xff\xd8":
        i = 2
        while i < len(b) - 9:
            if b[i] != 0xFF:
                i += 1
                continue
            m = b[i + 1]
            if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
                h, w = struct.unpack(">HH", b[i + 5:i + 9])
                return "jpg", (w, h)
            i += 2 + struct.unpack(">H", b[i + 2:i + 4])[0]
    return None, None


class TV:
    def __init__(self, ip, timeout=15):
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE  # LAN-only host with a Samsung-internal CA
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            ctx.minimum_version = ssl.TLSVersion.TLSv1
        ctx.set_ciphers("DEFAULT:@SECLEVEL=0")
        # No token yet (a new machine): the TV shows an Allow popup once and
        # hands back a token, which is saved for next time.
        token_file = ROOT / "secrets" / "tv-token.txt"
        token = token_file.read_text().strip() if token_file.exists() else ""
        name = base64.b64encode(CLIENT_NAME.encode()).decode()
        self.ws = websocket.create_connection(
            f"wss://{ip}:8002/api/v2/channels/samsung.remote.control?name={name}" + (f"&token={token}" if token else ""),
            sslopt={"context": ctx}, timeout=timeout if token else 60)
        # The TV may send other events first (seen: ms.remote.touchDisable while
        # the Allow popup is up); wait for the connect, or a refusal.
        hello = {}
        for _ in range(10):
            hello = json.loads(self.ws.recv())
            if hello.get("event") in ("ms.channel.connect", "ms.channel.unauthorized", "ms.channel.timeOut"):
                break
        if hello.get("event") != "ms.channel.connect":
            raise ConnectionError(f"TV did not accept the connection: {str(hello)[:200]}")
        new = (hello.get("data") or {}).get("token")
        if new and str(new) != token:
            token_file.parent.mkdir(parents=True, exist_ok=True)
            token_file.write_text(str(new), encoding="utf-8")

    def ask(self, event, data=None, wait=12):
        params = {"event": event, "to": "host"}
        if data is not None:
            params["data"] = data
        self.ws.send(json.dumps({"method": "ms.channel.emit", "params": params}))
        deadline = time.time() + wait
        while time.time() < deadline:
            msg = json.loads(self.ws.recv())
            if msg.get("event") == event:
                return msg.get("data")
        raise TimeoutError(event)

    def emit(self, event, data):
        self.ws.send(json.dumps({"method": "ms.channel.emit",
                                 "params": {"event": event, "to": "host", "data": data}}))

    def image(self, path):
        """Bytes of an image the TV holds, or None if it will not serve it."""
        data = self.ask("ed.apps.icon", {"iconPath": path})
        if not isinstance(data, dict) or not data.get("imageBase64"):
            return None
        return base64.b64decode(data["imageBase64"])

    def close(self):
        self.ws.close()


def refresh(ip):
    img_dir = CACHE / "img"
    img_dir.mkdir(parents=True, exist_ok=True)
    tv = TV(ip)
    stats = {"images": 0, "missing": 0}

    def save(path, stem):
        """Cache one TV image; returns (relative file, w, h) or (None, 0, 0)."""
        stem = re.sub(r"[^\w.-]", "_", stem)
        for old in img_dir.glob(stem + ".*"):
            kind, dims = image_info(old.read_bytes())
            if dims:
                return f"img/{old.name}", dims[0], dims[1]
        try:
            raw = tv.image(path)
        except Exception:
            raw = None
        kind, dims = image_info(raw or b"")
        if not dims:
            stats["missing"] += 1
            return None, 0, 0
        (img_dir / f"{stem}.{kind}").write_bytes(raw)
        stats["images"] += 1
        return f"img/{stem}.{kind}", dims[0], dims[1]

    try:
        installed = {str(a["appId"]): a for a in (tv.ask("ed.installedApp.get") or {}).get("data", [])}
        apps = []
        for app_id in SHOW_APPS:
            a = installed.get(app_id)
            if not a:
                continue
            icon, _, _ = save(a["icon"], "app-" + app_id)
            if not icon:
                # The TV sometimes answers 101 for app icons; reuse the newest snapshot's copy.
                saved = sorted((ROOT / "backup").glob(f"*/icons/{app_id}.png"))
                if saved:
                    (img_dir / f"app-{app_id}.png").write_bytes(saved[-1].read_bytes())
                    icon = f"img/app-{app_id}.png"
                    stats["missing"] -= 1
            apps.append({"id": app_id, "tizenId": TIZEN_IDS.get(app_id), "icon": icon,
                         "name": re.split(r"\s+[-＆&]\s+", a["name"])[0]})

        rows = []
        for entry in (tv.ask("ed.edenApp.get") or {}).get("data", []):
            if entry.get("name") in SKIP_FEEDS:
                continue
            for acc in entry.get("accelerators") or []:
                items = []
                for d in acc.get("appDatas") or []:
                    img, w, h = save(d["icon"], "pick-" + str(d["id"])) if d.get("icon") else (None, 0, 0)
                    items.append({"id": str(d["id"]), "title": d.get("title") or "",
                                  "subtitle": d.get("subtitle") or "", "img": img, "w": w, "h": h,
                                  "tizenId": d.get("appId"), "payload": d.get("action_play_url") or ""})
                if items:
                    rows.append({"appId": str(entry["appId"]),
                                 "app": re.split(r"\s+[-＆&]\s+", entry["name"])[0],
                                 "title": acc.get("title") or "", "items": items})
    finally:
        tv.close()

    feed = {"fetched": int(time.time()), "apps": apps, "rows": rows}
    (CACHE / "feed.json").write_text(json.dumps(feed, ensure_ascii=False, indent=1), encoding="utf-8")
    return feed, stats


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--ip", default="192.168.1.77")
    feed, stats = refresh(ap.parse_args().ip)
    print(f"apps: {len(feed['apps'])}  rows: {len(feed['rows'])}  "
          f"new images: {stats['images']}  not served: {stats['missing']}")
    for r in feed["rows"]:
        have = sum(1 for i in r["items"] if i["img"])
        sizes = sorted({(i["w"], i["h"]) for i in r["items"] if i["img"]})
        print(f"  {r['app']:<12} {r['title']:<28} {len(r['items']):>2} items, {have} with art {sizes}")
