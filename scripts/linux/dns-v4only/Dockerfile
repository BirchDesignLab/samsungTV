FROM alpine:3
RUN apk add --no-cache dnsmasq
# Answers with IPv6 addresses removed (filter-AAAA), everything else from AdGuard.
ENTRYPOINT ["dnsmasq", "-k", "--no-resolv", "--no-hosts", "--port=5354", "--listen-address=127.0.0.1", "--bind-interfaces", "--server=192.168.1.90", "--filter-AAAA", "--cache-size=0", "--log-facility=-"]
