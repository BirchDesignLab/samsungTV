"""Read-only probe: can the TV's LAN API hand out the artwork for the home-feed
picks (not just app icons)? Fetches a fresh feed and the first two images of
every row via ed.apps.icon, reports format and pixel size, saves samples.

Usage:  python scripts/probe-feed-images.py 192.168.1.77
Output: backup/<today>/feed-thumbs-sample/
"""
import base64
import datetime as dt
import json
import ssl
import struct
import sys
import time
from pathlib import Path

import websocket  # websocket-client

ROOT = Path(__file__).resolve().parent.parent
CLIENT_NAME = "PC backup (Claude)"  # must match the paired name or the TV re-prompts


def size_of(b):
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
                return "jpeg", (w, h)
            i += 2 + struct.unpack(">H", b[i + 2:i + 4])[0]
        return "jpeg", None
    return "unknown", None


def main():
    ip = sys.argv[1]
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    ctx.minimum_version = ssl.TLSVersion.TLSv1
    ctx.set_ciphers("DEFAULT:@SECLEVEL=0")
    token = (ROOT / "secrets" / "tv-token.txt").read_text().strip()
    name = base64.b64encode(CLIENT_NAME.encode()).decode()
    ws = websocket.create_connection(
        f"wss://{ip}:8002/api/v2/channels/samsung.remote.control?name={name}&token={token}",
        sslopt={"context": ctx}, timeout=15)
    hello = json.loads(ws.recv())
    if hello.get("event") != "ms.channel.connect":
        raise SystemExit(f"not connected: {hello}")

    def ask(event, data=None):
        params = {"event": event, "to": "host"}
        if data is not None:
            params["data"] = data
        ws.send(json.dumps({"method": "ms.channel.emit", "params": params}))
        deadline = time.time() + 12
        while time.time() < deadline:
            msg = json.loads(ws.recv())
            if msg.get("event") == event:
                return msg.get("data")
        raise TimeoutError(event)

    out = ROOT / "backup" / dt.date.today().isoformat() / "feed-thumbs-sample"
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    feed = ask("ed.edenApp.get")
    print(f"feed fetched in {time.time() - t0:.2f}s, {len(feed.get('data', []))} entries")
    for app in feed.get("data", []):
        for row in app.get("accelerators") or []:
            for item in (row.get("appDatas") or [])[:2]:
                t1 = time.time()
                try:
                    data = ask("ed.apps.icon", {"iconPath": item["icon"]})
                    raw = base64.b64decode((data or {}).get("imageBase64") or "")
                except Exception as e:
                    print(f"{app['name']:<16} FAILED {type(e).__name__}: {e}")
                    continue
                kind, dims = size_of(raw)
                print(f"{app['name']:<16} {row.get('title', '')[:26]:<26} {kind} {dims} "
                      f"{len(raw):>7} B  {time.time() - t1:.2f}s  {item.get('title', '')[:40]}")
                if raw:
                    (out / f"{app['name'].split()[0]}-{item['id']}.{kind}").write_bytes(raw)
    ws.close()


if __name__ == "__main__":
    main()
