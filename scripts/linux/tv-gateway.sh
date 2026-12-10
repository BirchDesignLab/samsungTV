#!/bin/sh
# Make this box the TVs' IPv4 gateway so their traffic can be measured (direction #3).
#
#   sudo sh scripts/linux/tv-gateway.sh up       # forwarding + NAT for every TV in devices.json
#   sudo sh scripts/linux/tv-gateway.sh down     # remove it all (TVs must point back at .254 first)
#   sudo sh scripts/linux/tv-gateway.sh status
#   sudo sh scripts/linux/tv-gateway.sh install  # systemd unit so it survives reboots
#
# On each TV: IP settings manual, Gateway = this box. Rollback on the TV:
# gateway back to the router (or IP settings automatic).
#
# What it does:
# - accepts forwarding from/to the TVs, ahead of Docker/ufw/Tailscale chains (own chain TV-GW)
# - MASQUERADE TV traffic leaving for the internet, so replies come back through
#   here too (otherwise the router answers the TV directly and we see half)
# - stops ICMP redirects, which would tell the TVs to use the router directly
# - turns on conntrack byte accounting + timestamps for the flow log
# - redirects plain DNS (port 53) a TV sends to any other server (e.g. Netflix -> 8.8.8.8)
#   to AdGuard here, so it gets logged and filtered like the rest (own nat chain TV-GW-DNS).
#   The capture still records the original destination as dns-bypass. DoT/DoH can't be redirected.
# Nothing is decrypted. The capture (tv-capture.py) records flow sizes and TLS server names only.
set -eu
[ "$(id -u)" = 0 ] || { echo "run with sudo" >&2; exit 1; }
IF="${TV_GW_IF:-enp4s0}"
LAN="${TV_GW_LAN:-192.168.1.0/24}"
SELF="${TV_GW_SELF:-192.168.1.90}"
DEVICES="${TV_GW_DEVICES:-/home/thobbs/tv-analytics/devices.json}"
SYSCTL=/etc/sysctl.d/90-tv-gateway.conf
UNIT=/etc/systemd/system/tv-gateway.service

tvs() { python3 -c 'import json,sys; print(" ".join(d["client"] for d in json.load(open(sys.argv[1])).values()))' "$DEVICES"; }

down() {
    iptables -D FORWARD -j TV-GW 2>/dev/null || true
    iptables -F TV-GW 2>/dev/null || true
    iptables -X TV-GW 2>/dev/null || true
    iptables -t nat -D POSTROUTING -j TV-GW-NAT 2>/dev/null || true
    iptables -t nat -F TV-GW-NAT 2>/dev/null || true
    iptables -t nat -X TV-GW-NAT 2>/dev/null || true
    iptables -t nat -D PREROUTING -j TV-GW-DNS 2>/dev/null || true
    iptables -t nat -F TV-GW-DNS 2>/dev/null || true
    iptables -t nat -X TV-GW-DNS 2>/dev/null || true
}

case "${1:-}" in
up)
    cat > "$SYSCTL" <<EOF
# tv-gateway.sh: this box forwards the TVs' traffic
net.ipv4.ip_forward = 1
net.ipv4.conf.all.send_redirects = 0
net.ipv4.conf.$IF.send_redirects = 0
net.netfilter.nf_conntrack_acct = 1
net.netfilter.nf_conntrack_timestamp = 1
EOF
    modprobe nf_conntrack
    sysctl -q -p "$SYSCTL"
    down
    iptables -N TV-GW
    iptables -t nat -N TV-GW-NAT
    iptables -t nat -N TV-GW-DNS
    for tv in $(tvs); do
        iptables -A TV-GW -i "$IF" -o "$IF" -s "$tv" -j ACCEPT
        iptables -A TV-GW -i "$IF" -o "$IF" -d "$tv" -m conntrack --ctstate ESTABLISHED,RELATED -j ACCEPT
        iptables -t nat -A TV-GW-NAT -s "$tv" ! -d "$LAN" -o "$IF" -j MASQUERADE
        for p in udp tcp; do
            iptables -t nat -A TV-GW-DNS -i "$IF" -s "$tv" ! -d "$SELF" -p "$p" --dport 53 -j DNAT --to-destination "$SELF:53"
        done
    done
    iptables -I FORWARD 1 -j TV-GW
    iptables -t nat -I POSTROUTING 1 -j TV-GW-NAT
    iptables -t nat -I PREROUTING 1 -j TV-GW-DNS
    echo "up for: $(tvs)"
    ;;
down)
    down
    rm -f "$SYSCTL"
    sysctl -q -w "net.ipv4.conf.all.send_redirects=1" "net.ipv4.conf.$IF.send_redirects=1"
    echo "down (ip_forward left on: Docker needs it)"
    ;;
status)
    iptables -S TV-GW 2>/dev/null || echo "no TV-GW chain"
    iptables -t nat -S TV-GW-NAT 2>/dev/null || true
    iptables -t nat -L TV-GW-DNS -v -n 2>/dev/null | tail -n +3 | awk '{print "  dns redirect " $1 " pkts  " $8 " -> " $9}'
    iptables -L TV-GW -v -n 2>/dev/null | tail -n +3 | awk '{print "  " $1 " pkts " $2 " bytes  " $8 " -> " $9}'
    sysctl net.ipv4.conf.all.send_redirects net.netfilter.nf_conntrack_acct
    ;;
install)
    cat > "$UNIT" <<EOF
[Unit]
Description=This box is the TVs' gateway (forward + NAT, see tv-gateway.sh)
After=network-online.target docker.service ufw.service
Wants=network-online.target

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/bin/sh $(cd "$(dirname "$0")" && pwd)/tv-gateway.sh up
ExecStop=/bin/sh $(cd "$(dirname "$0")" && pwd)/tv-gateway.sh down

[Install]
WantedBy=multi-user.target
EOF
    systemctl daemon-reload
    systemctl enable --now tv-gateway.service
    systemctl status tv-gateway.service --no-pager | head -5
    ;;
*)
    sed -n 2,20p "$0"; exit 1 ;;
esac
