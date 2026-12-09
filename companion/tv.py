"""Talking to a Samsung TV on the LAN: power state, open apps, power-on watcher."""
import base64
import json
import os
import ssl
import time
import urllib.request
import warnings

CLIENT_NAME = "PC backup (Claude)"   # must match the paired name or the TV re-prompts


def log(msg):
    print(msg, flush=True)


def power(ip):
    """'on', 'standby' or None (no answer: off or deep standby)."""
    try:
        with urllib.request.urlopen(f"http://{ip}:8001/api/v2/", timeout=2) as r:
            return json.loads(r.read()).get("device", {}).get("PowerState") or "on"
    except Exception:
        return None


def app_visible(ip, app_id):
    """True/False from the TV's app status, None if the TV won't say."""
    try:
        with urllib.request.urlopen(f"http://{ip}:8001/api/v2/applications/{app_id}", timeout=4) as r:
            v = json.loads(r.read()).get("visible")
        return None if v is None else bool(v)
    except Exception:
        return None


def rest_open(ip, app_id, timeout=10):
    req = urllib.request.Request(f"http://{ip}:8001/api/v2/applications/{app_id}", method="POST")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status


def open_until_visible(ip, app_id, budget=90):
    """At power-on the TV accepts the open (HTTP 200) while still starting up,
    then its own startup screen takes the front. Re-open until it stays in front."""
    end = time.time() + budget
    opens = 0
    time.sleep(4)
    while time.time() < end:
        if power(ip) != "on":
            log("watch: TV went off again; stop")
            return
        try:
            status = rest_open(ip, app_id)
            opens += 1
        except Exception as e:
            log(f"watch: open failed: {type(e).__name__}: {e}")
            time.sleep(4)
            continue
        time.sleep(5)
        v1 = app_visible(ip, app_id)
        time.sleep(5)
        v2 = app_visible(ip, app_id)
        log(f"watch: open #{opens} (HTTP {status}), visible {v1} then {v2}")
        if v1 and v2:
            return
        if v1 is None and v2 is None and opens >= 3:
            return
    log(f"watch: gave up after {opens} opens; app not in front")


def watcher(ip, app_id, steady=3, cooldown=120):
    """Open app_id when the TV turns on. A TV already on at start is left alone.

    While booting, the TV's power state flickers (on, gone, on again within a
    minute). Opening on each flicker re-opened TizenBrew while it was starting
    its own service, and TizenBrew showed "Launch Service failed" (2026-12-09).
    So: act only after `steady` "on" reads in a row (3 s apart), and at most
    once per `cooldown` seconds.
    """
    prev = power(ip)
    log(f"watch {ip}: TV is {prev or 'off'}; will open {app_id} when it turns on")
    armed = prev != "on"   # a TV already on at start is left alone
    run, last_open = 0, float("-inf")
    while True:
        time.sleep(3)
        cur = power(ip)
        if cur != "on":
            run = 0
            if time.time() - last_open > cooldown:
                armed = True
            continue
        run += 1
        if armed and run >= steady and time.time() - last_open > cooldown:
            armed = False
            last_open = time.time()
            open_until_visible(ip, app_id)


class Remote:
    """The TV's websocket remote channel (needs a paired token, else Allow pops up)."""

    def __init__(self, ip, token_file, timeout=15):
        import websocket  # websocket-client; only needed for deep links / native launch
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE   # LAN-only host with a Samsung-internal CA
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            ctx.minimum_version = ssl.TLSVersion.TLSv1
        ctx.set_ciphers("DEFAULT:@SECLEVEL=0")
        token = open(token_file).read().strip() if os.path.exists(token_file) else ""
        name = base64.b64encode(CLIENT_NAME.encode()).decode()
        self.ws = websocket.create_connection(
            f"wss://{ip}:8002/api/v2/channels/samsung.remote.control?name={name}" + (f"&token={token}" if token else ""),
            sslopt={"context": ctx}, timeout=timeout if token else 60)
        hello = {}
        for _ in range(10):
            hello = json.loads(self.ws.recv())
            if hello.get("event") in ("ms.channel.connect", "ms.channel.unauthorized", "ms.channel.timeOut"):
                break
        if hello.get("event") != "ms.channel.connect":
            raise ConnectionError(f"TV did not accept the connection: {str(hello)[:200]}")
        new = (hello.get("data") or {}).get("token")
        if new and str(new) != token:
            with open(token_file, "w") as f:
                f.write(str(new))

    def emit(self, event, data):
        self.ws.send(json.dumps({"method": "ms.channel.emit",
                                 "params": {"event": event, "to": "host", "data": data}}))

    def close(self):
        self.ws.close()


def launch(ip, token_file, store_id, tizen_id, payload):
    """Open an app. Store IDs go over REST; Tizen IDs and deep links over the remote channel."""
    if not payload and store_id.isdigit():
        status = rest_open(ip, store_id, timeout=8)
        return status == 200, f"REST {status}"
    tv = Remote(ip, token_file)
    try:
        data = {"appId": tizen_id or store_id, "action_type": "DEEP_LINK" if payload else "NATIVE_LAUNCH"}
        if payload:
            data["metaTag"] = payload
        tv.emit("ed.apps.launch", data)
        time.sleep(0.4)   # let the TV read it before the socket closes
    finally:
        tv.close()
    return True, "sent " + data["action_type"]
