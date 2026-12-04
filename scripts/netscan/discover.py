#!/usr/bin/env python3
"""LAN host discovery, stdlib only, read-only. Windows.

Finds every device on one subnet without needing it to answer ping:
  - ARP sweep (iphlpapi SendARP) + ICMP ping (TTL, latency)
  - mDNS / DNS-SD service browse (legacy-unicast queries to 224.0.0.251)
  - SSDP / UPnP M-SEARCH + device description XML
  - NetBIOS node status (UDP 137), WS-Discovery probe (UDP 3702)
  - IPv6 neighbours on the same link

Nothing is sent outside the subnet: multicast is link-scoped (TTL 1 for SSDP/WSD),
every unicast target and every fetched URL is checked against --subnet first.
No logins, no writes, no DNS lookups.

  python scripts/netscan/discover.py --subnet 192.168.1.0/24 --src 192.168.1.88 --out netscan/<date>/raw
"""
import argparse
import ctypes
import ipaddress
import json
import os
import re
import socket
import struct
import subprocess
import sys
import time
import urllib.request
import uuid
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

NET = None
SRC = None

KNOWN_SERVICES = """
_airplay._tcp _raop._tcp _googlecast._tcp _hap._tcp _hap._udp _homekit._tcp _companion-link._tcp
_ipp._tcp _ipps._tcp _printer._tcp _pdl-datastream._tcp _scanner._tcp _uscan._tcp _uscans._tcp
_http._tcp _https._tcp _ssh._tcp _sftp-ssh._tcp _smb._tcp _afpovertcp._tcp _device-info._tcp
_workstation._tcp _spotify-connect._tcp _sonos._tcp _amzn-wplay._tcp _amzn-alexa._tcp _matter._tcp
_matterc._udp _meshcop._udp _hue._tcp _esphomelib._tcp _home-assistant._tcp _mqtt._tcp _rtsp._tcp
_daap._tcp _nvstream._tcp _rdlink._tcp _sleep-proxy._udp _androidtvremote2._tcp _ecobee._tcp
_roku-rcp._tcp _viziocast._tcp _miio._udp _axis-video._tcp _nut._tcp _apple-mobdev2._tcp
_remotepairing._tcp _samsungmsf._tcp _xbox._tcp _shelly._tcp _tplink._tcp _rfb._tcp _adb._tcp
_adb-tls-connect._tcp _nfs._tcp _webdav._tcp _dlna._tcp _mediaremotetv._tcp _touch-able._tcp
_teamviewer._tcp _kerberos._tcp _plexmediasvr._tcp _oculusal._tcp _lg-smart-device._tcp
_bose-passport._tcp _soundtouch._tcp _ring._tcp _nest._tcp _wled._tcp _octoprint._tcp
""".split()


def in_scope(ip):
    try:
        return ipaddress.ip_address(ip) in NET
    except ValueError:
        return False


# ---------------------------------------------------------------- ARP + ping
def send_arp(ip):
    buf = ctypes.create_string_buffer(6)
    ln = ctypes.c_ulong(6)
    dst = struct.unpack("<I", socket.inet_aton(ip))[0]
    src = struct.unpack("<I", socket.inet_aton(SRC))[0]
    rc = ctypes.windll.iphlpapi.SendARP(dst, src, buf, ctypes.byref(ln))
    if rc == 0 and ln.value == 6:
        mac = ":".join("%02x" % b for b in buf.raw[:6])
        if mac != "00:00:00:00:00:00":
            return mac
    return None


def ping(ip):
    try:
        out = subprocess.run(["ping", "-n", "1", "-w", "900", "-S", SRC, ip],
                             capture_output=True, text=True, timeout=6).stdout
    except Exception:
        return None
    m = re.search(r"time[=<](\d+)ms\s+TTL=(\d+)", out)
    return {"rtt_ms": int(m.group(1)), "ttl": int(m.group(2))} if m else None


def sweep(passes):
    ips = [str(h) for h in NET.hosts()]
    hosts = {}
    for n in range(passes):
        with ThreadPoolExecutor(64) as ex:
            for ip, mac in zip(ips, ex.map(send_arp, ips)):
                if mac:
                    hosts.setdefault(ip, {"mac": mac, "seen_pass": n + 1})
        print("  arp pass %d: %d hosts" % (n + 1, len(hosts)), flush=True)
        if n + 1 < passes:
            time.sleep(4)
    with ThreadPoolExecutor(32) as ex:
        live = sorted(hosts, key=lambda i: int(i.split(".")[-1]))
        for ip, p in zip(live, ex.map(ping, live)):
            hosts[ip]["ping"] = p
    return hosts


# ---------------------------------------------------------------- DNS wire
def dns_name(name):
    out = b""
    for label in name.rstrip(".").split("."):
        b = label.encode("utf-8")
        out += bytes([len(b)]) + b
    return out + b"\0"


def dns_query(names, qtype=12, qu=True):
    hdr = struct.pack(">HHHHHH", 0, 0, len(names), 0, 0, 0)
    return hdr + b"".join(dns_name(n) + struct.pack(">HH", qtype, 0x8001 if qu else 1) for n in names)


def read_name(buf, off):
    labels, jumped, end, hops = [], False, off, 0
    while off < len(buf):
        l = buf[off]
        if l == 0:
            off += 1
            break
        if l & 0xC0 == 0xC0:
            if off + 1 >= len(buf):
                break
            if not jumped:
                end = off + 2
            off = ((l & 0x3F) << 8) | buf[off + 1]
            jumped = True
            hops += 1
            if hops > 30:
                break
            continue
        labels.append(buf[off + 1:off + 1 + l].decode("utf-8", "replace"))
        off += 1 + l
    return ".".join(labels), (end if jumped else off)


def parse_dns(buf):
    recs = []
    try:
        _, _, qd, an, ns, ar = struct.unpack(">HHHHHH", buf[:12])
        off = 12
        for _ in range(qd):
            _, off = read_name(buf, off)
            off += 4
        for _ in range(an + ns + ar):
            name, off = read_name(buf, off)
            t, _c, _ttl, rdl = struct.unpack(">HHIH", buf[off:off + 10])
            off += 10
            rd = buf[off:off + rdl]
            val = None
            if t == 12:
                val, _ = read_name(buf, off)
            elif t == 33 and rdl >= 6:
                tgt, _ = read_name(buf, off + 6)
                val = {"port": struct.unpack(">H", rd[4:6])[0], "target": tgt}
            elif t == 16:
                val, i = {}, 0
                while i < len(rd):
                    n = rd[i]
                    s = rd[i + 1:i + 1 + n].decode("utf-8", "replace")
                    i += 1 + n
                    if s:
                        k, _, v = s.partition("=")
                        val[k] = v[:200]
            elif t == 1 and rdl == 4:
                val = socket.inet_ntoa(rd)
            elif t == 28 and rdl == 16:
                val = socket.inet_ntop(socket.AF_INET6, rd)
            off += rdl
            recs.append((name, t, val))
    except Exception:
        pass
    return recs


# ---------------------------------------------------------------- mDNS
def mcast_socket(ttl):
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind((SRC, 0))
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(SRC))
    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, ttl)
    return s


def mdns_scan():
    s = mcast_socket(255)  # 224.0.0.251 is link-local; routers never forward it
    listeners = [s]
    try:  # also hear devices that ignore the unicast-reply bit and answer to the group
        g = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        g.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        g.bind(("", 5353))
        g.setsockopt(socket.IPPROTO_IP, socket.IP_ADD_MEMBERSHIP,
                     socket.inet_aton("224.0.0.251") + socket.inet_aton(SRC))
        listeners.append(g)
    except OSError as e:
        print("  mdns: group listener unavailable (%s)" % e, flush=True)
    per = {}

    def ask(names, qtype=12, wait=2.5):
        import select
        for i in range(0, len(names), 12):
            s.sendto(dns_query(names[i:i + 12], qtype), ("224.0.0.251", 5353))
            time.sleep(0.05)
        end = time.time() + wait
        while time.time() < end:
            r, _, _ = select.select(listeners, [], [], max(0.05, end - time.time()))
            for sock in r:
                try:
                    data, addr = sock.recvfrom(9000)
                except OSError:
                    continue
                if not in_scope(addr[0]) or addr[0] == SRC:
                    continue
                d = per.setdefault(addr[0], {"types": set(), "instances": {}, "srv": {}, "txt": {}, "names": set()})
                for name, t, val in parse_dns(data):
                    if t == 12 and name == "_services._dns-sd._udp.local":
                        d["types"].add(val)
                    elif t == 12 and val:
                        d["instances"].setdefault(name, set()).add(val)
                    elif t == 33 and val:
                        d["srv"][name] = val
                    elif t == 16 and val is not None:
                        d["txt"][name] = val
                    elif t in (1, 28) and val:
                        d["names"].add("%s=%s" % (name, val))

    for _ in range(2):
        ask(["_services._dns-sd._udp.local"])
    types = set(t + ".local" for t in KNOWN_SERVICES)
    for d in per.values():
        types |= {t for t in d["types"] if t}
    for _ in range(2):
        ask(sorted(types))
    missing = sorted({i for d in per.values() for v in d["instances"].values() for i in v
                      if not any(i in x["srv"] for x in per.values())})
    if missing:
        ask(missing, qtype=255)
    for sock in listeners:
        sock.close()
    out = {}
    for ip, d in per.items():
        out[ip] = {"types": sorted(d["types"]),
                   "instances": {k: sorted(v) for k, v in d["instances"].items()},
                   "srv": d["srv"], "txt": d["txt"], "names": sorted(d["names"])}
    return out


# ---------------------------------------------------------------- SSDP / UPnP
def strip_ns(tag):
    return tag.rsplit("}", 1)[-1]


def parse_device_xml(xml_bytes):
    out = {}
    try:
        root = ET.fromstring(xml_bytes)
    except ET.ParseError:
        return out
    devs = []
    for el in root.iter():
        if strip_ns(el.tag) == "device":
            d = {}
            for ch in el:
                t = strip_ns(ch.tag)
                if t in ("friendlyName", "manufacturer", "modelName", "modelNumber", "modelDescription",
                         "serialNumber", "UDN", "deviceType", "presentationURL", "manufacturerURL"):
                    d[t] = (ch.text or "").strip()[:200]
                elif t == "serviceList":
                    d["services"] = [{strip_ns(x.tag): (x.text or "").strip() for x in svc
                                      if strip_ns(x.tag) in ("serviceType", "controlURL")} for svc in ch]
            devs.append(d)
    out["devices"] = devs
    return out


def ssdp_scan():
    s = mcast_socket(1)
    found = {}
    for st in ("ssdp:all", "upnp:rootdevice", "ssdp:all"):
        msg = ("M-SEARCH * HTTP/1.1\r\nHOST: 239.255.255.250:1900\r\nMAN: \"ssdp:discover\"\r\n"
               "MX: 2\r\nST: %s\r\n\r\n" % st).encode()
        s.sendto(msg, ("239.255.255.250", 1900))
        end = time.time() + 3.5
        while time.time() < end:
            s.settimeout(max(0.05, end - time.time()))
            try:
                data, addr = s.recvfrom(65535)
            except (socket.timeout, OSError):
                break
            if not in_scope(addr[0]):
                continue
            hdr = {}
            for line in data.decode("utf-8", "replace").split("\r\n")[1:]:
                k, sep, v = line.partition(":")
                if sep:
                    hdr[k.strip().upper()] = v.strip()
            d = found.setdefault(addr[0], {"servers": set(), "st": set(), "locations": set()})
            if hdr.get("SERVER"):
                d["servers"].add(hdr["SERVER"])
            if hdr.get("ST"):
                d["st"].add(hdr["ST"])
            if hdr.get("LOCATION"):
                d["locations"].add(hdr["LOCATION"])
    s.close()
    out = {}
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for ip, d in found.items():
        desc = {}
        for loc in sorted(d["locations"]):
            m = re.match(r"https?://(\d+\.\d+\.\d+\.\d+)[:/]", loc)
            if not m or not in_scope(m.group(1)):
                desc[loc] = {"skipped": "location outside subnet"}
                continue
            try:
                with opener.open(loc, timeout=5) as r:
                    desc[loc] = parse_device_xml(r.read(400000))
            except Exception as e:
                desc[loc] = {"error": str(e)[:120]}
        out[ip] = {"servers": sorted(d["servers"]), "st": sorted(d["st"]), "descriptions": desc}
    return out


# ---------------------------------------------------------------- NetBIOS / WSD
def nbstat(ip):
    q = struct.pack(">HHHHHH", 0x4E53, 0, 1, 0, 0, 0) + b"\x20CK" + b"A" * 30 + b"\x00" + struct.pack(">HH", 0x21, 1)
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    s.bind((SRC, 0))
    s.settimeout(1.5)
    try:
        s.sendto(q, (ip, 137))
        data, _ = s.recvfrom(2048)
        n = data[56]
        names = []
        for i in range(n):
            e = data[57 + 18 * i:57 + 18 * (i + 1)]
            flags = struct.unpack(">H", e[16:18])[0]
            names.append({"name": e[:15].decode("ascii", "replace").strip(), "suffix": "%02x" % e[15],
                          "group": bool(flags & 0x8000)})
        return names
    except Exception:
        return None
    finally:
        s.close()


def wsd_scan():
    probe = ('<?xml version="1.0" encoding="utf-8"?><soap:Envelope xmlns:soap="http://www.w3.org/2003/05/soap-envelope" '
             'xmlns:wsa="http://schemas.xmlsoap.org/ws/2004/08/addressing" '
             'xmlns:wsd="http://schemas.xmlsoap.org/ws/2005/04/discovery"><soap:Header>'
             '<wsa:To>urn:schemas-xmlsoap-org:ws:2005:04:discovery</wsa:To>'
             '<wsa:Action>http://schemas.xmlsoap.org/ws/2005/04/discovery/Probe</wsa:Action>'
             '<wsa:MessageID>urn:uuid:%s</wsa:MessageID></soap:Header><soap:Body><wsd:Probe/></soap:Body>'
             '</soap:Envelope>' % uuid.uuid4()).encode()
    s = mcast_socket(1)
    out = {}
    for _ in range(2):
        s.sendto(probe, ("239.255.255.250", 3702))
        end = time.time() + 3
        while time.time() < end:
            s.settimeout(max(0.05, end - time.time()))
            try:
                data, addr = s.recvfrom(65535)
            except (socket.timeout, OSError):
                break
            if not in_scope(addr[0]) or addr[0] == SRC:
                continue
            txt = data.decode("utf-8", "replace")
            types = re.findall(r"<[^>]*Types[^>]*>([^<]+)<", txt)
            xaddrs = re.findall(r"<[^>]*XAddrs[^>]*>([^<]+)<", txt)
            out[addr[0]] = {"types": types, "xaddrs": xaddrs}
    s.close()
    return out


# ---------------------------------------------------------------- IPv6 neighbours
def ipv6_neighbours(alias):
    ps = ("ping -6 -n 2 -w 800 ff02::1%%%s | Out-Null; "
          "Get-NetNeighbor -AddressFamily IPv6 -InterfaceAlias '%s' | "
          "Where-Object { $_.LinkLayerAddress -notmatch '^(33-33|00-00-00|FF-FF)' -and $_.LinkLayerAddress } | "
          "Select-Object IPAddress,LinkLayerAddress,State | ConvertTo-Json -Compress")
    try:
        idx = subprocess.run(["powershell", "-NoProfile", "-Command",
                              "(Get-NetAdapter -Name '%s').ifIndex" % alias],
                             capture_output=True, text=True, timeout=20).stdout.strip()
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps % (idx, alias)],
                             capture_output=True, text=True, timeout=40).stdout.strip()
        rows = json.loads(out) if out else []
        if isinstance(rows, dict):
            rows = [rows]
        res = {}
        for r in rows:
            mac = r["LinkLayerAddress"].replace("-", ":").lower()
            res.setdefault(mac, []).append(r["IPAddress"])
        return res
    except Exception as e:
        return {"error": str(e)[:200]}


def main():
    global NET, SRC
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--subnet", required=True)
    ap.add_argument("--src", required=True, help="this PC's address on that subnet")
    ap.add_argument("--alias", default="Ethernet", help="Windows adapter name, for IPv6 neighbours")
    ap.add_argument("--out", required=True)
    ap.add_argument("--passes", type=int, default=3)
    a = ap.parse_args()
    NET = ipaddress.ip_network(a.subnet)
    SRC = a.src
    if not NET.is_private or NET.num_addresses > 1024 or ipaddress.ip_address(SRC) not in NET:
        sys.exit("refusing: subnet must be a private network of at most /22 that contains --src")
    os.makedirs(a.out, exist_ok=True)
    res = {"subnet": a.subnet, "src": SRC, "started": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    print("arp/ping sweep", flush=True)
    res["hosts"] = sweep(a.passes)
    live = sorted(res["hosts"], key=lambda i: int(i.split(".")[-1]))
    print("mdns", flush=True)
    res["mdns"] = mdns_scan()
    print("ssdp", flush=True)
    res["ssdp"] = ssdp_scan()
    print("netbios", flush=True)
    with ThreadPoolExecutor(32) as ex:
        res["netbios"] = {ip: n for ip, n in zip(live, ex.map(nbstat, live)) if n}
    print("ws-discovery", flush=True)
    res["wsd"] = wsd_scan()
    print("ipv6 neighbours", flush=True)
    res["ipv6"] = ipv6_neighbours(a.alias)
    for src_name in ("mdns", "ssdp", "wsd"):  # devices heard only via multicast
        for ip in res[src_name]:
            if ip not in res["hosts"] and ip != SRC:
                res["hosts"][ip] = {"mac": send_arp(ip), "seen_pass": src_name}
    res["finished"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
    path = os.path.join(a.out, "discovery.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)
    print("\n%d hosts -> %s" % (len(res["hosts"]), path))
    for ip in sorted(res["hosts"], key=lambda i: int(i.split(".")[-1])):
        h = res["hosts"][ip]
        tags = [k for k in ("mdns", "ssdp", "netbios", "wsd") if ip in res[k]]
        print("  %-15s %s  ping=%s  %s" % (ip, h.get("mac"), h.get("ping"), ",".join(tags)))


if __name__ == "__main__":
    main()
