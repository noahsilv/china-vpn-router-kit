#!/bin/sh
# Run on Linux with dnsmasq and iproute2 in a disposable network namespace.
set -eu
dir=$(mktemp -d)
trap 'rm -rf "$dir"' EXIT
root=$dir/policy
mkdir "$root"
main=$dir/dnsmasq.conf
printf 'conf-file=%s/split-dns.conf\n' "$root" > "$main"
export DNS_MAIN="$main" DNS_RULE_COUNT=1
input() { printf '# china-route-split compact\nserver=/cn/%s\n' "$1"; }
input 223.5.5.5 | sh router/install-dns.sh "$root" /bin/true
input 223.5.5.5 | sh router/install-dns.sh "$root" /bin/false
if input 1.1.1.1 | sh router/install-dns.sh "$root" /bin/false; then exit 1; fi
grep -Fxq "server=/cn/223.5.5.5" "$root/split-dns.conf"
printf 'conf-dir=%s\n' "$root" >> "$main"
if input 1.1.1.1 | sh router/install-dns.sh "$root" /bin/true; then exit 1; fi
ip link add wan0 type dummy
ip link add tunnel0 type dummy
ip link set wan0 up
ip addr add 192.0.2.2/24 dev wan0
ip rule add priority 1000 table 120
ip route add 1.0.1.0/24 via 192.0.2.1 dev wan0 table 120
sync_routes() { sh router/sync-routes.sh 120 wan0 192.0.2.1 tunnel0 "$dir/routes"; }
echo 13.107.136.0/22 > "$dir/routes"
sync_routes
sync_routes
ip route get 13.107.136.1 | grep -q 'dev wan0'
ip route show table 120 proto 242 | grep -q '13.107.136.0/22'
: > "$dir/routes"
sync_routes
test -z "$(ip route show table 120 proto 242)"
ip route show table 120 | grep -q '1.0.1.0/24'
