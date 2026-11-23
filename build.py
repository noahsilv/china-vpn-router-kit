"""Compile public feeds into router inputs. Requires Python 3.10+."""
import argparse
import hashlib
import ipaddress as ip
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import urllib.request
import uuid
import zipfile

APNIC = "https://ftp.apnic.net/stats/apnic/delegated-apnic-latest"
DOMAINS = "https://raw.githubusercontent.com/felixonmars/dnsmasq-china-list/master/accelerated-domains.china.conf"
MICROSOFT = "https://endpoints.office.com/endpoints/worldwide?clientrequestid="
LIMIT = 24 * 1024 * 1024
LABEL = r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?"
DOMAIN = re.compile(rf"{LABEL}(?:\.{LABEL})*")
SYNC = {"sharepoint.com", "sharepointonline.com"}


def fetch(url):
    with urllib.request.urlopen(url, timeout=45) as response:
        if not response.geturl().startswith("https://"):
            raise ValueError("feed redirected away from HTTPS")
        data = response.read(LIMIT + 1)
        length = response.headers.get("Content-Length")
        if len(data) > LIMIT or (length and len(data) != int(length)):
            raise ValueError("oversized or incomplete feed")
        return data.decode("utf-8-sig")


def china_networks(raw):
    nets = []
    rows = raw.splitlines()
    headers = [s.split("|") for s in rows if s.startswith("2|apnic|")]
    records = [s.split("|") for s in rows if s.startswith("apnic|") and "|summary" not in s]
    if len(headers) != 1 or len(records) != int(headers[0][3]):
        raise ValueError("incomplete APNIC delegation file")
    for row in records:
        if row[:3] != ["apnic", "CN", "ipv4"] or row[6] not in {"allocated", "assigned"}:
            continue
        start, count = ip.IPv4Address(row[3]), int(row[4])
        if count <= 0:
            raise ValueError("invalid allocation size")
        nets.extend(ip.summarize_address_range(start, start + count - 1))
    if not nets:
        raise ValueError("no CN allocations")
    return list(ip.collapse_addresses(nets))


def microsoft_networks(raw):
    nets = set()
    for area in json.loads(raw):
        if area["serviceArea"] == "SharePoint" and area["category"] == "Optimize":
            for cidr in area.get("ips", []):
                net = ip.ip_network(cidr)
                if net.version == 4:
                    if net.prefixlen < 8 or not net.is_global:
                        raise ValueError("unexpected Microsoft scope")
                    nets.add(net)
    if not nets:
        raise ValueError("no Microsoft sync IPv4 prefixes")
    return sorted(nets)


def china_domains(raw):
    result = set()
    for line in raw.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        fields = line.lower().split("/")
        if len(fields) != 3 or fields[0] != "server=":
            raise ValueError("unknown china-list record")
        name = fields[1]
        if len(name) > 253 or not DOMAIN.fullmatch(name):
            raise ValueError("invalid domain in china-list")
        ip.ip_address(fields[2])
        result.add(name)
    return result


def lines(values):
    return "".join(f"{value}\n" for value in values)


def wireguard_destinations(direct, local):
    # Complement of direct and local IPv4 space for a single internet-exit peer.
    reserved = ["0.0.0.0/8", "10.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8",
                "169.254.0.0/16", "172.16.0.0/12", "192.168.0.0/16", "224.0.0.0/3"]
    excluded = ip.collapse_addresses([*direct, *map(ip.IPv4Network, reserved), *local])
    cursor = 0
    for net in excluded:
        first = int(net.network_address)
        if cursor < first:
            yield from ip.summarize_address_range(ip.IPv4Address(cursor), ip.IPv4Address(first - 1))
        cursor = int(net.broadcast_address) + 1
    if cursor < 2**32:
        yield from ip.summarize_address_range(ip.IPv4Address(cursor), ip.IPv4Address(2**32 - 1))


def compile_policy(profile, resolver, china, ms, domains):
    resolver = ip.IPv4Address(resolver)
    # One suffix covers every .cn child. Deduplicate nested suffixes too.
    names = {"cn", *domains}
    names.update(SYNC if ms else ())
    suffixes = sorted(n for n in names if not any(
        ".".join(n.split(".")[i:]) in names for i in range(1, n.count(".") + 1)))
    direct = list(ip.collapse_addresses([*china, *ms]))
    if any(n.prefixlen < 8 or not n.is_global for n in direct):
        raise ValueError("unexpected direct-route scope")
    # A domestic DNS server can be an address on the LAN; do not export a
    # route to that address via net_gateway. Owners verify its existing path.
    return {
        "split-dns.conf": f"# china-route-split {profile}\n" + lines(
            f"server=/{name}/{resolver}" for name in suffixes),
        "direct-domains.txt": lines("+." + name for name in suffixes),
        "direct-ipv4.txt": lines(direct),
        "m365-ipv4.txt": lines(ms),
        "openvpn-routes.conf": lines(
            f"route {net.network_address} {net.netmask} net_gateway" for net in direct),
    }


def build(args):
    inputs = {}
    def read(label, url):
        data = fetch(url)
        inputs[label] = hashlib.sha256(data.encode()).hexdigest()
        return data

    china = china_networks(read("apnic", APNIC))
    if not 1000 <= len(china) <= 30000:
        raise ValueError("unexpected CN prefix count")
    domains = set()
    if args.profile == "full":
        domains = china_domains(read("china-list", DOMAINS))
        if not 60000 <= len(domains) <= 250000:
            raise ValueError("unexpected china-list size")
    ms = [] if args.no_m365 else microsoft_networks(
        read("microsoft", MICROSOFT + str(args.client_id or uuid.uuid4())))
    files = compile_policy(args.profile, args.resolver, china, ms, domains)
    if args.wireguard:
        files["wireguard-allowed-ips.txt"] = ", ".join(map(str, wireguard_destinations(
            [*china, *ms], args.wg_local))) + "\n"
    files["NOTICE.md"] = Path(__file__).with_name("NOTICE.md").read_text(encoding="utf-8")
    if args.profile == "full":
        files["dnsmasq-china-list-LICENSE.txt"] = read(
            "china-list-license", DOMAINS.rsplit("/", 1)[0] + "/LICENSE")
    files["manifest.json"] = json.dumps({
        "profile": args.profile, "china_ipv4_prefixes": len(china),
        "m365_ipv4_prefixes": len(ms), "dns_suffixes": files["direct-domains.txt"].count("\n"),
        "inputs_sha256": inputs,
        "files_sha256": {n: hashlib.sha256(s.encode()).hexdigest() for n, s in files.items()}
    }, indent=2) + "\n"
    dest = Path(args.output)
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as temp:
        path = Path(temp.name)
    try:
        with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, data in files.items():
                archive.writestr(name, data)
        os.replace(path, dest)
    finally:
        path.unlink(missing_ok=True)
    print(files["manifest.json"])


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", default="policy.zip")
    p.add_argument("--profile", choices=["compact", "full"], default="compact")
    p.add_argument("--resolver", type=ip.IPv4Address, default="223.5.5.5",
                   help="reachable domestic DNS resolver")
    p.add_argument("--no-m365", action="store_true", help="omit Microsoft sync exceptions")
    p.add_argument("--client-id", type=uuid.UUID, help="stable locally generated Microsoft request UUID")
    p.add_argument("--wireguard", action="store_true", help="export IPv4 AllowedIPs for one exit peer")
    p.add_argument("--wg-local", type=ip.IPv4Network, action="append", default=[],
                   help="additional directly reachable prefix to omit from WireGuard AllowedIPs")
    try:
        build(p.parse_args())
    except (ValueError, OSError, IndexError, KeyError, TypeError) as exc:
        sys.exit(f"Policy build failed: {exc}")


if __name__ == "__main__":
    main()
