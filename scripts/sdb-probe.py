"""Minimal read-only sdb (Tizen debug bridge, port 26101) client.

Purpose: prove the TV's Developer Mode accepts this PC (Host PC IP is right)
and read the TV's capability list, without installing Tizen Studio.
Only opens the services named on the command line; default is "capability:".

Usage:  python scripts/sdb-probe.py 192.168.1.77 ["capability:" ...]
"""
import socket
import struct
import sys

A_CNXN, A_OPEN, A_OKAY, A_CLSE, A_WRTE = 0x4E584E43, 0x4E45504F, 0x59414B4F, 0x45534C43, 0x45545257
NAMES = {A_CNXN: "CNXN", A_OPEN: "OPEN", A_OKAY: "OKAY", A_CLSE: "CLSE", A_WRTE: "WRTE"}
VERSION, MAX_PAYLOAD = 0x02000000, 4096


def pack(cmd, a0, a1, data=b""):
    return struct.pack("<6I", cmd, a0, a1, len(data), sum(data) & 0xFFFFFFFF, cmd ^ 0xFFFFFFFF) + data


def recv_exact(s, n):
    buf = b""
    while len(buf) < n:
        chunk = s.recv(n - len(buf))
        if not chunk:
            raise ConnectionError(f"TV closed the connection after {len(buf)}/{n} bytes")
        buf += chunk
    return buf


def recv_msg(s):
    cmd, a0, a1, length, _, _ = struct.unpack("<6I", recv_exact(s, 24))
    return cmd, a0, a1, (recv_exact(s, length) if length else b"")


def service(s, name, local_id):
    s.sendall(pack(A_OPEN, local_id, 0, name.encode() + b"\0"))
    out = b""
    while True:
        cmd, a0, _, data = recv_msg(s)
        if cmd == A_WRTE:
            out += data
            s.sendall(pack(A_OKAY, local_id, a0))
        elif cmd == A_CLSE:
            return out
        elif cmd != A_OKAY:
            return out + f"\n[unexpected {NAMES.get(cmd, hex(cmd))}]".encode()


def main():
    ip = sys.argv[1]
    services = sys.argv[2:] or ["capability:"]
    s = socket.create_connection((ip, 26101), timeout=8)
    s.sendall(pack(A_CNXN, VERSION, MAX_PAYLOAD, b"host::\0"))
    cmd, a0, a1, data = recv_msg(s)
    print(f"handshake: {NAMES.get(cmd, hex(cmd))} version={a0:#x} maxpayload={a1} banner={data!r}")
    if cmd != A_CNXN:
        return
    for i, name in enumerate(services, start=1):
        try:
            out = service(s, name, i)
            print(f"--- {name}\n{out.decode('utf-8', 'replace')}")
        except Exception as e:
            print(f"--- {name}\nFAILED: {type(e).__name__}: {e}")
            break
    s.close()


if __name__ == "__main__":
    main()
