#!/usr/bin/env python3
"""Blocking-mode experiment for AdGuard Home (direction #4).

Question: how does the TV react to the way a blocked lookup is answered?
Does it retry harder after REFUSED than after NXDOMAIN or 0.0.0.0, and does
a longer TTL on blocked answers calm it down?

Arms (one per day, rotated so each arm gets mixed weekdays):
  null10    AdGuard "default": 0.0.0.0 / ::, NOERROR, TTL 10 s  (the baseline)
  refused10 REFUSED, TTL 10 s
  nxdom10   NXDOMAIN, TTL 10 s
  null3600  0.0.0.0 / ::, TTL 3600 s

State lives in ~/tv-analytics/experiment.json: the schedule plus a log of
every switch. The query log records each answer's status, so the arm can be
checked against the data too. Analysis: scripts/analytics/blocking-experiment.py.

  blocking-experiment.py status
  blocking-experiment.py start [--blocks 4] [--from YYYY-MM-DD]
  blocking-experiment.py rotate          # daily, from the systemd timer
  blocking-experiment.py stop            # back to the baseline, schedule ends
  blocking-experiment.py set ARM         # manual, logged

Runs on the Linux box next to AdGuard (API on 127.0.0.1:3000, no auth).
"""
import argparse, datetime as dt, json, os, random, sys, urllib.request

API = "http://127.0.0.1:3000"
STATE = os.path.expanduser("~/tv-analytics/experiment.json")
ARMS = {
    "null10":    {"blocking_mode": "default",  "blocked_response_ttl": 10},
    "refused10": {"blocking_mode": "refused",  "blocked_response_ttl": 10},
    "nxdom10":   {"blocking_mode": "nxdomain", "blocked_response_ttl": 10},
    "null3600":  {"blocking_mode": "default",  "blocked_response_ttl": 3600},
}
BASELINE = "null10"


def api(path, body=None):
    req = urllib.request.Request(API + path, method="POST" if body is not None else "GET")
    data = None
    if body is not None:
        data = json.dumps(body).encode()
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, data, timeout=10) as r:
        raw = r.read()
    return json.loads(raw) if raw.strip().startswith(b"{") else None


def current():
    d = api("/control/dns_info")
    now = {"blocking_mode": d["blocking_mode"], "blocked_response_ttl": d["blocked_response_ttl"]}
    arm = next((k for k, v in ARMS.items() if v == now), None)
    return arm, now


def load():
    if os.path.exists(STATE):
        with open(STATE) as f:
            return json.load(f)
    return {"schedule": [], "log": []}


def save(st):
    tmp = STATE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(st, f, indent=1)
    os.replace(tmp, STATE)


def apply(st, arm, why):
    api("/control/dns_config", ARMS[arm])
    got, raw = current()
    if got != arm:
        sys.exit(f"switch to {arm} did not stick: AdGuard reports {raw}")
    st["log"].append({"time": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
                      "arm": arm, **ARMS[arm], "why": why})
    print(f"{arm}: {ARMS[arm]} ({why})")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status")
    s = sub.add_parser("start")
    s.add_argument("--blocks", type=int, default=4, help="each block = every arm once, shuffled")
    s.add_argument("--from", dest="start", help="first day, default today")
    sub.add_parser("rotate")
    sub.add_parser("stop")
    m = sub.add_parser("set")
    m.add_argument("arm", choices=ARMS)
    a = ap.parse_args()

    st = load()
    today = dt.date.today()

    if a.cmd == "status":
        arm, raw = current()
        print("now:", arm or "(not an arm)", raw)
        sched = st["schedule"]
        if sched:
            print(f"schedule: {sched[0]['day']} .. {sched[-1]['day']}, {len(sched)} days")
            for e in sched:
                mark = "<- today" if e["day"] == today.isoformat() else ""
                print(f"  {e['day']}  {e['arm']:<10}{mark}")
        for e in st["log"][-5:]:
            print("log:", e["time"], e["arm"], e["why"])
        return

    if a.cmd == "start":
        first = dt.date.fromisoformat(a.start) if a.start else today
        rng = random.Random(first.isoformat())   # same start day, same order
        days, prev = [], None
        for _ in range(a.blocks):
            block = list(ARMS)
            rng.shuffle(block)
            while block[0] == prev:              # no arm two days running
                rng.shuffle(block)
            days += block
            prev = block[-1]
        st["schedule"] = [{"day": (first + dt.timedelta(i)).isoformat(), "arm": arm}
                          for i, arm in enumerate(days)]
        if first == today:
            apply(st, days[0], "start")
        save(st)
        print(f"{len(days)} days, {first} .. {first + dt.timedelta(len(days) - 1)}")
        return

    if a.cmd == "rotate":
        sched = {e["day"]: e["arm"] for e in st["schedule"]}
        if not sched:
            print("no schedule")
            return
        want = sched.get(today.isoformat())
        if want is None:
            if today.isoformat() > max(sched):
                if current()[0] != BASELINE:
                    apply(st, BASELINE, "schedule ended")
                    save(st)
                else:
                    print("schedule ended, baseline already on")
            else:
                print("schedule not started yet")
            return
        if current()[0] != want:
            apply(st, want, "rotate")
            save(st)
        else:
            print(f"{want} already on")
        return

    if a.cmd == "stop":
        st["schedule"] = []
        apply(st, BASELINE, "stop")
        save(st)
        return

    if a.cmd == "set":
        apply(st, a.arm, "manual")
        save(st)


if __name__ == "__main__":
    main()
