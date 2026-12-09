#!/usr/bin/env python3
"""Flow + server-name log for TVs routed through this box (direction #3).

Needs tv-gateway.sh up (the TVs use this box as their gateway), plus the
`conntrack` and `tshark` packages. Runs as root (systemd: install-tv-capture.sh).

Two streams, both private, written under <data>/capture/:
  flows-YYYY-MM.ndjson  one line per finished connection (from conntrack):
      end, dur, dev, proto, dst, dport, up_bytes, down_bytes, up_pkts, down_pkts
  hello-YYYY-MM.ndjson  one line per connection opening (from tshark):
      time, dev, kind (tls|quic|http|dns-bypass), dst, dport, name, ja4
      tls/quic: SNI from the ClientHello; http: Host header;
      dns-bypass: a DNS query (port 53/853) sent anywhere except this box.

Nothing is decrypted and no payload is kept. The capture filter only lets
through TLS handshake records, QUIC long-header packets, plain HTTP and DNS
not addressed to this box, so video streams cost almost nothing.

  sudo python3 scripts/linux/tv-capture.py [--data /home/thobbs/tv-analytics] [--if enp4s0]
"""
import argparse, datetime as dt, json, os, re, subprocess, sys, threading, time

KV = re.compile(r"(\w[\w-]*)=(\S+)")


def now_iso(ts=None):
    t = dt.datetime.fromtimestamp(ts if ts is not None else time.time()).astimezone()
    return t.isoformat(timespec="milliseconds")


class Writer:
    """Append to <dir>/<prefix>-YYYY-MM.ndjson, files owned by the data folder's owner."""

    def __init__(self, folder, prefix, uid, gid):
        self.folder, self.prefix, self.uid, self.gid = folder, prefix, uid, gid
        self.lock = threading.Lock()

    def write(self, row):
        path = os.path.join(self.folder, f"{self.prefix}-{row.get('end', row.get('time'))[:7]}.ndjson")
        new = not os.path.exists(path)
        with self.lock, open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row) + "\n")
        if new:
            os.chown(path, self.uid, self.gid)


def devices(data):
    with open(os.path.join(data, "devices.json")) as f:
        return {d["client"]: slug for slug, d in json.load(f).items()}


def flows(ips, me, out):
    """conntrack DESTROY events: one per finished connection, with byte counts."""
    cmd = ["conntrack", "-E", "-e", "DESTROY", "-o", "timestamp,extended"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True, bufsize=1)
    for line in p.stdout:
        # [1796851234.123456]  [DESTROY] ipv4 2 tcp 6 src=.. dst=.. sport=.. dport=.. packets=.. bytes=.. src=.. ... [ASSURED] delta-time=12
        parts = line.split()
        if len(parts) < 6 or "ipv4" not in parts:
            continue
        proto = parts[parts.index("ipv4") + 2]
        orig, reply = {}, {}
        cur = orig
        for k, v in KV.findall(line):   # the second src= starts the reply direction
            if k == "src" and "src" in cur:
                cur = reply
            cur.setdefault(k, v)
        src = orig.get("src")
        if src not in ips or orig.get("dst") == me:   # lookups to this box are in the DNS log already
            continue
        try:
            end = float(parts[0].strip("[]"))
        except ValueError:
            end = time.time()
        extra = reply
        out.write({
            "end": now_iso(end), "dur": int(extra.get("delta-time", 0) or 0),
            "dev": ips[src], "proto": proto, "dst": orig.get("dst"), "dport": int(orig.get("dport", 0) or 0),
            "up_bytes": int(orig.get("bytes", 0)), "down_bytes": int(reply.get("bytes", 0)),
            "up_pkts": int(orig.get("packets", 0)), "down_pkts": int(reply.get("packets", 0)),
        })
    sys.exit(f"conntrack exited {p.wait()}")


def hellos(ips, iface, me, out):
    srcs = " or ".join(f"src host {ip}" for ip in ips)
    bpf = (f"({srcs}) and ("
           f"(tcp and tcp[((tcp[12]&0xf0)>>2)]=0x16) or "      # TLS handshake record
           f"(udp port 443 and udp[8]&0x80!=0) or "            # QUIC long header (Initial)
           f"(tcp dst port 80) or "
           f"((port 53 or port 853) and not dst host {me}))")
    fields = ["frame.time_epoch", "ip.src", "ip.dst", "tcp.dstport", "udp.dstport",
              "tls.handshake.extensions_server_name", "tls.handshake.ja4", "http.host",
              "dns.qry.name", "quic.version", "tls.handshake.type"]
    cmd = ["tshark", "-i", iface, "-p", "-l", "-n", "-Q", "-f", bpf,
           "-Y", "tls.handshake.type == 1 or http.request or (dns and dns.flags.response == 0) or tcp.dstport == 853",
           "-T", "fields", "-E", "separator=\t", "-E", "occurrence=f"]
    for f in fields:
        cmd += ["-e", f]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True, bufsize=1)
    for line in p.stdout:
        v = (line.rstrip("\n").split("\t") + [""] * len(fields))[:len(fields)]
        t, src, dst, tport, uport, sni, ja4, host, qname, quic, hs = v
        if src not in ips:
            continue
        port = int(tport or uport or 0)
        if qname or port == 853:
            kind, name = "dns-bypass", qname
        elif host:
            kind, name = "http", host
        elif sni or hs:
            kind, name = ("quic" if quic else "tls"), sni
        else:
            continue
        out.write({"time": now_iso(float(t)), "dev": ips[src], "kind": kind, "dst": dst,
                   "dport": port, "name": name, "ja4": ja4 or None})
    sys.exit(f"tshark exited {p.wait()}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="/home/thobbs/tv-analytics")
    ap.add_argument("--if", dest="iface", default="enp4s0")
    ap.add_argument("--me", default="192.168.1.90", help="this box (the TVs' DNS server)")
    a = ap.parse_args()
    folder = os.path.join(a.data, "capture")
    st = os.stat(a.data)
    os.makedirs(folder, exist_ok=True)
    os.chown(folder, st.st_uid, st.st_gid)
    ips = devices(a.data)
    print(f"capturing {ips} on {a.iface} -> {folder}", flush=True)
    t1 = threading.Thread(target=flows, args=(ips, a.me, Writer(folder, "flows", st.st_uid, st.st_gid)), daemon=True)
    t2 = threading.Thread(target=hellos, args=(ips, a.iface, a.me, Writer(folder, "hello", st.st_uid, st.st_gid)), daemon=True)
    t1.start(); t2.start()
    while t1.is_alive() and t2.is_alive():
        time.sleep(5)
    sys.exit("a capture stream stopped")   # systemd restarts us


if __name__ == "__main__":
    main()
