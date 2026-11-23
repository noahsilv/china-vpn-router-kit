#!/bin/sh
# Check the native consumers against a small, offline policy in an isolated namespace.
set -eu
dir=$(mktemp -d)
vpn_dir=$(mktemp -d /etc/openvpn/client/split-test.XXXXXX)
wg_file=$(mktemp --suffix=.conf /etc/wireguard/split-test.XXXXXX)
trap 'rm -rf "$dir" "$vpn_dir"; rm -f "$wg_file"' EXIT
python3 - "$dir" <<'PY'
import ipaddress as ip
from pathlib import Path
import sys
import build

root = Path(sys.argv[1])
rules = root / "china-route-split/current"
rules.mkdir(parents=True)
china = [ip.IPv4Network("1.0.1.0/24")]
ms = [ip.IPv4Network("13.107.136.0/22")]
files = build.compile_policy("compact", "223.5.5.5", china, ms, [])
for name in ("direct-domains.txt", "direct-ipv4.txt"):
    (rules / name).write_text(files[name])
(root / "routes.conf").write_text(files["openvpn-routes.conf"])
(root / "allowed").write_text(", ".join(map(str, build.wireguard_destinations(china + ms, []))))
PY

# Supply the two existing gateway settings omitted from the partial profile.
sed '/^  enable: true$/a\  nameserver: [1.1.1.1]' examples/mihomo.yaml > "$dir/config.yaml"
printf '  - MATCH,DIRECT\n' >> "$dir/config.yaml"
"$1" -t -d "$dir" -f "$dir/config.yaml"

# OpenVPN parses nested config files before listing cipher support.
cp "$dir/routes.conf" "$vpn_dir/routes.conf"
printf 'config %s/routes.conf\n' "$vpn_dir" > "$vpn_dir/client.conf"
/usr/sbin/openvpn --config "$vpn_dir/client.conf" --show-ciphers > /dev/null
echo "OpenVPN parsed the exported routes"

ip link add splitwg type wireguard
public=$(wg genkey | wg pubkey)
printf '[Peer]\nPublicKey = %s\nAllowedIPs = ' "$public" > "$wg_file"
cat "$dir/allowed" >> "$wg_file"
printf '\n' >> "$wg_file"
/usr/bin/wg setconf splitwg "$wg_file"
wg show splitwg allowed-ips > "$dir/actual"
python3 - "$dir/actual" <<'PY'
import ipaddress as ip
from pathlib import Path
import sys
nets = [ip.ip_network(n) for n in Path(sys.argv[1]).read_text().split()[1:]]
for addr, tunneled in [("1.0.1.2", False), ("13.107.136.1", False), ("8.8.8.8", True)]:
    assert any(ip.ip_address(addr) in n for n in nets) == tunneled
PY
