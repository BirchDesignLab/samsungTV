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


# Last time each TV asked the Companion for something (Home calls /api/stats as
# it loads), so the watcher can tell Home actually came up.
_seen = {}


def seen(ip):
    _seen[ip] = time.time()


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


def open_until_visible(ip, app_id, budget=90, poll=2, steady=3, hidden=5):
    """Open app_id and keep it in front while the TV finishes starting up.

    Two things hide the app right after an open, and they need opposite handling:
    - the TV's own startup screen takes the front: open again (TizenBrew is
      already running, so this just brings it back);
    - TizenBrew exits and relaunches itself in debug mode (how it injects
      modules and runs autolaunch). Re-opening during that gap starts a second,
      non-debug copy that skips autolaunch, leaving TizenBrew's module list on
      screen instead of Home (2026-12-10).
    So open once, then poll every `poll` s: done once it is visible `steady`
    polls in a row; re-open only after `hidden` hidden polls in a row (longer
    than TizenBrew's relaunch gap).
    """
    end = time.time() + budget
    opens = 0
    while time.time() < end:
        if power(ip) != "on":
            log("watch: TV went off again; stop")
            return
        try:
            status = rest_open(ip, app_id)
            opens += 1
        except Exception as e:
            log(f"watch: open failed: {type(e).__name__}: {e}")
            time.sleep(poll * 2)
            continue
        seen, shown, gone, unknown = [], 0, 0, 0
        while time.time() < end:
            time.sleep(poll)
            v = app_visible(ip, app_id)
            seen.append("1" if v else "?" if v is None else "0")
            shown, gone = (shown + 1, 0) if v else (0, gone + 1)
            unknown = unknown + 1 if v is None else 0
            if shown >= steady:
                log(f"watch: open #{opens} (HTTP {status}) in front [{''.join(seen)}]")
                return True
            if gone >= hidden:
                break
        log(f"watch: open #{opens} (HTTP {status}) not in front [{''.join(seen)}]")
        if unknown >= hidden and opens >= 3:
            return
    log(f"watch: gave up after {opens} opens; app not in front")


def nudge(ip, token_file, since, keys, wait=15):
    """TizenBrew loses its autolaunch after relaunching itself in debug mode
    (upstream reisxd/TizenBrew#151, open), leaving its module list on screen.
    If Home hasn't called the Companion within `wait` s of TizenBrew coming to
    the front, press `keys` (Enter opens the focused module, Home) and check again."""
    def home_up(t):
        end = time.time() + t
        while time.time() < end:
            if _seen.get(ip, 0) > since:
                return True
            time.sleep(1)
        return False
    if home_up(wait):
        log("watch: Home is up")
        return
    try:
        tv = Remote(ip, token_file)
        try:
            for k in keys:
                tv.key(k)
                time.sleep(0.6)
        finally:
            tv.close()
    except Exception as e:
        log(f"watch: nudge failed: {type(e).__name__}: {e}")
        return
    log(f"watch: Home not up after {wait}s; pressed {' '.join(keys)}: " + ("Home is up" if home_up(10) else "still no Home"))


def watcher(ip, app_id, steady=2, cooldown=120, token_file=None, nudge_keys=("KEY_ENTER",)):
    """Open app_id when the TV turns on. A TV already on at start is left alone.

    While booting, the TV's power state flickers (on, gone, on again within a
    minute). Opening on each flicker re-opened TizenBrew while it was starting
    its own service, and TizenBrew showed "Launch Service failed" (2026-12-09).
    So: act only after `steady` "on" reads in a row (3 s apart), and at most
    once per `cooldown` seconds. With a token file, nudge TizenBrew past its
    module list if Home doesn't come up on its own (see nudge).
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
            if open_until_visible(ip, app_id) and token_file and nudge_keys:
                nudge(ip, token_file, last_open, list(nudge_keys))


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

    def key(self, k):
        self.ws.send(json.dumps({"method": "ms.remote.control", "params": {
            "Cmd": "Click", "DataOfCmd": k, "Option": "false", "TypeOfRemote": "SendRemoteKey"}}))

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
