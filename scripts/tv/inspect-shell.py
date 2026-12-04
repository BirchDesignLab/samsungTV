"""Look inside the shell running on the TV through its remote web inspector.

Relaunch the app in debug mode and forward the port first:
    sdb -s 192.168.1.77:26101 shell 0 debug QuietHome0.Home      (prints "port: N")
    sdb -s 192.168.1.77:26101 forward tcp:9333 tcp:N
then:
    python scripts/tv/inspect-shell.py [--shot build/tv-shot.png] [--eval "js expr"]

Prints console errors seen since attach, a state summary, and optionally saves a
screenshot of the page (what the shell draws, not the TV's whole screen).
Needs `websocket-client`.
"""
import argparse
import base64
import json
import time
import urllib.request

import websocket

SUMMARY = """(function(){
  function t(id){var e=document.getElementById(id);return e?e.textContent:null;}
  var w=null;try{w=JSON.parse(localStorage.getItem('sky.weather'));}catch(e){}
  return JSON.stringify({ua:navigator.userAgent, time:t('time'), wx:t('wx'), blk:t('blk'),
    slots:document.querySelectorAll('.slot').length, weather:w, size:[innerWidth,innerHeight],
    tizen:!!(window.tizen&&tizen.application)});
})()"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=9333)
    ap.add_argument("--shot")
    ap.add_argument("--eval")
    ap.add_argument("--wait", type=float, default=4.0, help="seconds to collect console output")
    a = ap.parse_args()
    pages = json.loads(urllib.request.urlopen(f"http://127.0.0.1:{a.port}/json", timeout=5).read())
    ws = websocket.create_connection(pages[0]["webSocketDebuggerUrl"], timeout=20)
    n = [0]

    def call(method, params=None):
        n[0] += 1
        ws.send(json.dumps({"id": n[0], "method": method, "params": params or {}}))
        while True:
            m = json.loads(ws.recv())
            if m.get("id") == n[0]:
                return m
            log(m)

    def log(m):
        meth = m.get("method", "")
        if meth == "Runtime.exceptionThrown":
            print("EXCEPTION:", m["params"]["exceptionDetails"].get("exception", {}).get("description") or m["params"]["exceptionDetails"].get("text"))
        elif meth == "Runtime.consoleAPICalled":
            print("console." + m["params"]["type"] + ":", " ".join(str(x.get("value", x.get("description", ""))) for x in m["params"]["args"]))
        elif meth == "Log.entryAdded":
            e = m["params"]["entry"]
            print(f"log.{e['level']}: {e.get('text')} {e.get('url', '')}")

    call("Runtime.enable")
    call("Log.enable")
    end = time.time() + a.wait
    ws.settimeout(0.5)
    while time.time() < end:
        try:
            log(json.loads(ws.recv()))
        except websocket.WebSocketTimeoutException:
            pass
    ws.settimeout(20)
    r = call("Runtime.evaluate", {"expression": SUMMARY, "returnByValue": True})
    print("STATE:", r.get("result", {}).get("result", {}).get("value"))
    if a.eval:
        ws.settimeout(90)
        r = call("Runtime.evaluate", {"expression": a.eval, "returnByValue": True, "awaitPromise": True})
        print("EVAL:", json.dumps(r.get("result", {}).get("result", {}).get("value")))
    if a.shot:
        try:
            r = call("Page.captureScreenshot", {"format": "png"})
        except websocket.WebSocketTimeoutException:
            r = {"error": "timed out (this TV's inspector does not support screenshots)"}
        data = r.get("result", {}).get("data")
        if data:
            open(a.shot, "wb").write(base64.b64decode(data))
            print("screenshot saved:", a.shot)
        else:
            print("screenshot not available:", r.get("error"))
    ws.close()


if __name__ == "__main__":
    main()
