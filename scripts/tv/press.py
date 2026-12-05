"""Press remote keys on the TV over the LAN, optionally opening Home in TizenBrew first.

  python scripts/tv/press.py --home                 # open the Home module in TizenBrew
  python scripts/tv/press.py --home RIGHT ENTER     # ...then press keys (after --wait s)
  python scripts/tv/press.py RETURN                 # just keys
  python scripts/tv/press.py --running 111299001912 # is that app running? (store id)

Keys are Samsung names without the KEY_ prefix (LEFT RIGHT UP DOWN ENTER RETURN HOME ...).
Uses the remote-control websocket (:8002, token in secrets/tv-token.txt) and the
:8001 REST API. Written 2026-12-05 to test the TizenBrew module without the remote.
"""
import argparse, base64, json, ssl, time, urllib.request, warnings
from pathlib import Path

import websocket

ROOT = Path(__file__).resolve().parents[2]
BREW = "xvvl3S1bvH.TizenBrewStandalone"
MODULE = {"moduleName": "BirchDesignLab/samsungTV@main", "moduleType": "gh", "args": ""}


def running(ip, app):
    try:
        return urllib.request.urlopen(f"http://{ip}:8001/api/v2/applications/{app}", timeout=5).read().decode().strip()
    except Exception as e:
        return f"error: {e}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("keys", nargs="*")
    ap.add_argument("--ip", default="192.168.1.77")
    ap.add_argument("--home", action="store_true", help="open the Home module in TizenBrew first")
    ap.add_argument("--wait", type=float, default=15, help="seconds to wait after --home")
    ap.add_argument("--hold", type=float, default=0,
                    help="connect first, then wait this long before the keys (the TV may refuse new connections while a popup is up)")
    ap.add_argument("--running", action="append", default=[], help="print this app's state at the end")
    a = ap.parse_args()

    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE  # LAN-only host with a Samsung-internal CA
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        ctx.minimum_version = ssl.TLSVersion.TLSv1
    ctx.set_ciphers("DEFAULT:@SECLEVEL=0")
    token = (ROOT / "secrets" / "tv-token.txt").read_text().strip()
    name = base64.b64encode(b"samsungTV-project").decode()
    ws = websocket.create_connection(
        f"wss://{a.ip}:8002/api/v2/channels/samsung.remote.control?name={name}&token={token}",
        sslopt={"context": ctx}, timeout=10)
    ws.recv()
    if a.home:
        ws.send(json.dumps({"method": "ms.channel.emit", "params": {"event": "ed.apps.launch", "to": "host", "data": {
            "appId": BREW, "action_type": "DEEP_LINK", "metaTag": json.dumps(MODULE)}}}))
        print("asked TizenBrew to open Home; waiting", a.wait, "s")
        time.sleep(a.wait)
    if a.hold:
        print("connected; holding", a.hold, "s", flush=True)
        time.sleep(a.hold)
    for k in a.keys:
        ws.send(json.dumps({"method": "ms.remote.control", "params": {
            "Cmd": "Click", "DataOfCmd": "KEY_" + k.upper(), "Option": "false", "TypeOfRemote": "SendRemoteKey"}}))
        print("pressed", k.upper())
        time.sleep(1.2)
    ws.close()
    if a.running:
        time.sleep(6)
        for app in a.running:
            print(running(a.ip, app))


if __name__ == "__main__":
    main()
