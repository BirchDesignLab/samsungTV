"""Snapshot everything a non-rooted Samsung Tizen TV exposes on the LAN.

Read-only: nothing on the TV is changed. The one side effect is that the first
run asks the TV to pair this PC as a "remote" -> press Allow on the TV.

Writes to backup/<date>/ :
  device-info.json     /api/v2/ identity (model, DUID, MACs, developer mode)
  apps-installed.json  full installed-app list   (websocket API, needs Allow)
  apps-home.json       apps pinned to the Smart Hub bar
  apps-detail.json     per-app version / running / visible   (REST)
  icons/<appId>.png    app icons as the TV serves them
  ssdp.json            SSDP announcements from the TV
  upnp/*.xml           every UPnP/DIAL descriptor + SCPD it advertises
  dial-apps.json       DIAL app states
  open-ports.json      full TCP scan + HTTP banner per open port
  manifest.json        what ran, what failed

NOT obtainable from a retail TV (no root): firmware image, system/picture
settings, app logins and app data.

Usage:  python scripts/backup-tv.py --ip 192.168.1.77 [--skip ws,ports]
"""
import argparse
import asyncio
import base64
import datetime as dt
import json
import re
import socket
import ssl
import time
import urllib.request
from pathlib import Path
from urllib.parse import urljoin, urlparse

ROOT = Path(__file__).resolve().parent.parent
TOKEN_FILE = ROOT / "secrets" / "tv-token.txt"
CLIENT_NAME = "PC backup (Claude)"

# Fallback probe list, only used if the websocket app list is unavailable.
KNOWN_APPS = {
    "Netflix": ["11101200001", "3201907018807"],
    "YouTube": ["111299001912"],
    "Prime Video": ["3201512006785", "3201910019365"],
    "Apple TV": ["3201807016597"],
    "HBO Max / Max": ["3201601007230", "3202301029760"],
    "Disney+": ["3201901017640"],
    "Hulu": ["3201601007625"],
    "Spotify": ["3201606009684"],
    "Samsung TV Plus": ["3201710015037"],
    "Plex": ["3201512006963"],
    "Steam Link": ["3201702011851"],
    "Internet": ["org.tizen.browser", "3201907018784"],
}
DIAL_NAMES = ["YouTube", "Netflix", "AmazonInstantVideo", "com.spotify.Spotify.TVv2"]


def log(msg):
    print(f"[{dt.datetime.now():%H:%M:%S}] {msg}", flush=True)


def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")


def http_get(url, timeout=5, context=None):
    req = urllib.request.Request(url, headers={"User-Agent": "tv-backup"})
    with urllib.request.urlopen(req, timeout=timeout, context=context) as r:
        return r.status, dict(r.headers), r.read()


def lan_tls_context():
    # The TV's LAN API presents a certificate from a Samsung-internal CA that no
    # trust store knows, on an old TLS stack. Verification is off for this one
    # LAN host only; its identity was checked via /api/v2/ before pairing.
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE
    ctx.minimum_version = ssl.TLSVersion.TLSv1
    ctx.set_ciphers("DEFAULT:@SECLEVEL=0")
    return ctx


# --------------------------------------------------------------------------- steps
def step_device(ip, out):
    _, _, body = http_get(f"http://{ip}:8001/api/v2/")
    info = json.loads(body)
    dump(out / "device-info.json", info)
    d = info.get("device", {})
    return f"{d.get('modelName')} dev={d.get('developerMode')} devIP={d.get('developerIP')}"


def step_ws(ip, out, wait):
    import websocket  # websocket-client

    name = base64.b64encode(CLIENT_NAME.encode()).decode()
    url = f"wss://{ip}:8002/api/v2/channels/samsung.remote.control?name={name}"
    if TOKEN_FILE.exists():
        url += f"&token={TOKEN_FILE.read_text().strip()}"
    else:
        log(f">>> TV should now show a popup for '{CLIENT_NAME}' - press ALLOW (waiting {wait}s)")
    ws = websocket.create_connection(url, sslopt={"context": lan_tls_context()}, timeout=wait)
    try:
        hello = json.loads(ws.recv())
        if hello.get("event") != "ms.channel.connect":
            raise RuntimeError(f"pairing not accepted: {json.dumps(hello)[:300]}")
        token = (hello.get("data") or {}).get("token")
        if token:
            TOKEN_FILE.parent.mkdir(parents=True, exist_ok=True)
            TOKEN_FILE.write_text(str(token), encoding="utf-8")
        ws.settimeout(12)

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

        installed = ask("ed.installedApp.get")
        dump(out / "apps-installed.json", installed)
        apps = (installed or {}).get("data") or []
        notes = [f"{len(apps)} installed apps"]

        try:
            dump(out / "apps-home.json", ask("ed.edenApp.get"))
        except Exception as e:  # not all model years answer this
            notes.append(f"home list failed: {e}")

        icons = 0
        for app in apps:
            path = app.get("icon")
            if not path:
                continue
            try:
                data = ask("ed.apps.icon", {"iconPath": path})
                b64 = (data or {}).get("imageBase64")
                if b64:
                    safe = re.sub(r"[^\w.-]", "_", str(app.get("appId")))
                    (out / "icons").mkdir(parents=True, exist_ok=True)
                    (out / "icons" / f"{safe}.png").write_bytes(base64.b64decode(b64))
                    icons += 1
            except Exception:
                pass
        notes.append(f"{icons} icons")
        return ", ".join(notes), [str(a.get("appId")) for a in apps]
    finally:
        ws.close()


def step_app_detail(ip, out, app_ids):
    detail = {}
    for app_id in app_ids:
        try:
            _, _, body = http_get(f"http://{ip}:8001/api/v2/applications/{app_id}", timeout=6)
            detail[app_id] = json.loads(body)
        except Exception as e:
            detail[app_id] = {"error": str(e)}
    dump(out / "apps-detail.json", detail)
    ok = sum(1 for v in detail.values() if "error" not in v)
    return f"{ok}/{len(detail)} apps answered"


def step_ssdp(ip, out, seconds=6):
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    probe.connect((ip, 9))
    bind_ip = probe.getsockname()[0]
    probe.close()

    msg = "\r\n".join([
        "M-SEARCH * HTTP/1.1", "HOST: 239.255.255.250:1900", 'MAN: "ssdp:discover"',
        "MX: 3", "ST: ssdp:all", "", "",
    ]).encode()
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
    s.bind((bind_ip, 0))
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(bind_ip))
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 2)
    s.settimeout(1)
    for target in (("239.255.255.250", 1900), (ip, 1900), ("239.255.255.250", 1900)):
        s.sendto(msg, target)

    seen = {}
    deadline = time.time() + seconds
    while time.time() < deadline:
        try:
            data, addr = s.recvfrom(8192)
        except socket.timeout:
            continue
        if addr[0] != ip:
            continue
        hdrs = {}
        for line in data.decode("utf-8", "replace").split("\r\n")[1:]:
            if ":" in line:
                k, v = line.split(":", 1)
                hdrs[k.strip().upper()] = v.strip()
        seen[hdrs.get("USN", str(len(seen)))] = hdrs
    s.close()

    locations = sorted({h["LOCATION"] for h in seen.values() if h.get("LOCATION")})
    fetched, dial_base = {}, None
    (out / "upnp").mkdir(parents=True, exist_ok=True)

    def save(url):
        if url in fetched:
            return None
        try:
            _, headers, body = http_get(url, timeout=6)
        except Exception as e:
            fetched[url] = {"error": str(e)}
            return None
        u = urlparse(url)
        fname = re.sub(r"[^\w.-]", "_", f"{u.port}{u.path}").strip("_") or str(u.port)
        if not fname.endswith(".xml"):
            fname += ".xml"
        (out / "upnp" / fname).write_bytes(body)
        fetched[url] = {"file": f"upnp/{fname}", "headers": headers}
        return headers, body

    for loc in locations:
        got = save(loc)
        if not got:
            continue
        headers, body = got
        for k, v in headers.items():
            if k.lower() == "application-url":
                dial_base = v
        for scpd in re.findall(rb"<SCPDURL>\s*(.*?)\s*</SCPDURL>", body):
            save(urljoin(loc, scpd.decode()))

    dump(out / "ssdp.json", {"announcements": list(seen.values()), "fetched": fetched})

    note = f"{len(seen)} announcements, {len(fetched)} descriptors"
    if dial_base:
        dial = {}
        for name in DIAL_NAMES:
            try:
                status, _, body = http_get(urljoin(dial_base, name), timeout=5)
                dial[name] = {"status": status, "body": body.decode("utf-8", "replace")}
            except Exception as e:
                dial[name] = {"error": str(e)}
        dump(out / "dial-apps.json", {"application_url": dial_base, "apps": dial})
        note += f", DIAL at {dial_base}"
    return note


async def _scan(ip, ports, timeout, conc):
    sem = asyncio.Semaphore(conc)
    found = []

    async def one(port):
        async with sem:
            try:
                _, w = await asyncio.wait_for(asyncio.open_connection(ip, port), timeout)
                found.append(port)
                w.close()
            except Exception:
                pass

    await asyncio.gather(*(one(p) for p in ports))
    return sorted(found)


def step_ports(ip, out):
    t0 = time.time()
    found = set(asyncio.run(_scan(ip, range(1, 65536), 1.5, 600)))
    # second, slower pass over ports Samsung TVs are known to use (Wi-Fi drops SYNs)
    likely = [1900, 7000, 7001, 7011, 7100, 7250, 7676, 7677, 7678, 8001, 8002, 8080, 8187,
              8443, 9080, 9110, 9119, 9197, 9999, 15500, 26101, 32768, 32769, 55000]
    found |= set(asyncio.run(_scan(ip, likely, 3.0, 50)))

    ctx = lan_tls_context()
    result = {}
    for port in sorted(found):
        entry = {}
        for scheme in ("http", "https"):
            try:
                status, headers, body = http_get(f"{scheme}://{ip}:{port}/", timeout=4,
                                                 context=ctx if scheme == "https" else None)
                entry[scheme] = {"status": status, "server": headers.get("Server"),
                                 "type": headers.get("Content-Type"),
                                 "body": body[:200].decode("utf-8", "replace")}
                break
            except urllib.error.HTTPError as e:
                entry[scheme] = {"status": e.code, "server": e.headers.get("Server")}
                break
            except Exception as e:
                entry[scheme] = {"error": str(e)[:160]}
        result[str(port)] = entry
    dump(out / "open-ports.json", {"scanned": "tcp 1-65535", "seconds": round(time.time() - t0),
                                   "open": result})
    return f"{len(found)} open tcp ports: {sorted(found)}"


# --------------------------------------------------------------------------- main
def main():
    import urllib.error  # noqa: F401  (used in step_ports)

    ap = argparse.ArgumentParser()
    ap.add_argument("--ip", required=True)
    ap.add_argument("--out", default=str(ROOT / "backup" / dt.date.today().isoformat()))
    ap.add_argument("--skip", default="", help="comma list of: ws,ssdp,ports")
    ap.add_argument("--wait", type=int, default=90, help="seconds to wait for Allow on the TV")
    args = ap.parse_args()
    out, skip = Path(args.out), set(filter(None, args.skip.split(",")))
    out.mkdir(parents=True, exist_ok=True)
    manifest = {"ip": args.ip, "started": dt.datetime.now().isoformat(timespec="seconds"), "steps": {}}

    def run(name, fn):
        log(f"{name} ...")
        try:
            res = fn()
            manifest["steps"][name] = {"ok": True, "note": res if isinstance(res, str) else res[0]}
            log(f"{name} ok: {manifest['steps'][name]['note']}")
            return res
        except Exception as e:
            manifest["steps"][name] = {"ok": False, "error": f"{type(e).__name__}: {e}"}
            log(f"{name} FAILED: {type(e).__name__}: {e}")
            return None
        finally:
            dump(out / "manifest.json", manifest)

    run("device", lambda: step_device(args.ip, out))

    app_ids = None
    if "ws" not in skip:
        res = run("apps (websocket)", lambda: step_ws(args.ip, out, args.wait))
        if res:
            app_ids = res[1]
    if not app_ids:
        app_ids = [i for ids in KNOWN_APPS.values() for i in ids]
        manifest["apps_detail_source"] = "fallback known-ID list (websocket list unavailable)"
    run("app detail (REST)", lambda: step_app_detail(args.ip, out, app_ids))

    if "ssdp" not in skip:
        run("ssdp/upnp", lambda: step_ssdp(args.ip, out))
    if "ports" not in skip:
        run("port scan", lambda: step_ports(args.ip, out))

    manifest["finished"] = dt.datetime.now().isoformat(timespec="seconds")
    dump(out / "manifest.json", manifest)
    log(f"done -> {out}")


if __name__ == "__main__":
    main()
