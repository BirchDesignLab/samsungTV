"""Type text into whatever text box is focused on the TV (on-screen keyboard open).

Uses the TV's LAN remote API (wss :8002, token in secrets/tv-token.txt), the same
channel a phone remote uses for its keyboard. Sends nothing else: no key presses.

  python scripts/tv/send-text.py "BirchDesignLab/samsungTV@main"
  python scripts/tv/send-text.py "text" --end     # also close the keyboard (Done)

Prints the events the TV sends back; "ms.remote.imeStart" means a keyboard is open.
Written 2026-12-05 to add a TizenBrew module name without remote typing.
"""
import argparse, base64, json, ssl, time, warnings
from pathlib import Path

import websocket

ROOT = Path(__file__).resolve().parents[2]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("text")
    ap.add_argument("--ip", default="192.168.1.77")
    ap.add_argument("--end", action="store_true", help="send SendInputEnd after the text")
    ap.add_argument("--wait", type=int, default=0,
                    help="stay connected up to N seconds and send when a keyboard opens")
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

    def drain(seconds):
        ws.settimeout(0.5)
        end = time.time() + seconds
        while time.time() < end:
            try:
                msg = json.loads(ws.recv())
            except websocket.WebSocketTimeoutException:
                continue
            d = msg.get("data")
            if msg.get("event") == "ms.channel.connect":
                d = "(connected)"
            elif isinstance(d, str) and msg.get("event", "").startswith("ms.remote.ime"):
                try:
                    d = "text now: " + repr(base64.b64decode(d).decode("utf-8", "replace"))
                except Exception:
                    pass
            print("TV:", msg.get("event"), str(d)[:120])

    if a.wait:
        # Some TVs only sync a keyboard that opens while we are connected.
        print("waiting up to %d s for a keyboard to open..." % a.wait)
        ws.settimeout(0.5)
        end, seen = time.time() + a.wait, False
        while time.time() < end and not seen:
            try:
                msg = json.loads(ws.recv())
            except websocket.WebSocketTimeoutException:
                continue
            print("TV:", msg.get("event"))
            seen = msg.get("event") == "ms.remote.imeStart"
        if not seen:
            print("no keyboard opened; nothing sent")
            ws.close()
            return
        time.sleep(1)
    else:
        drain(2)
    ws.send(json.dumps({"method": "ms.remote.control", "params": {
        "Cmd": base64.b64encode(a.text.encode()).decode(),
        "DataOfCmd": "base64", "TypeOfRemote": "SendInputString"}}))
    print("sent:", a.text)
    drain(2)
    if a.end:
        ws.send(json.dumps({"method": "ms.remote.control",
                            "params": {"TypeOfRemote": "SendInputEnd"}}))
        print("sent: SendInputEnd")
        drain(2)
    ws.close()


if __name__ == "__main__":
    main()
