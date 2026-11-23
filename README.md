# China VPN Router Kit

Use your existing VPN on a home gateway in China while keeping domestic IPv4 traffic on your local internet connection. The kit pairs split DNS with routing rules. A domestic DNS lookup can find a nearby server, and a direct route can avoid an overseas round trip. The speed gain depends on your ISP, VPN exit and destination.

[Gateway setup guide](docs/setup.md) · [Latest release](https://github.com/noahsilv/china-vpn-router-kit/releases/latest) · [Download the AI setup skill](https://github.com/noahsilv/china-vpn-router-kit/releases/latest/download/china-route-split.skill)

## Quick start

Download and extract the release source archive. On a computer with Python 3.10 or newer, open the project directory and build the default compact policy. This step runs entirely on the computer and leaves the gateway configuration untouched.

```sh
python3 build.py --output policy.zip
python3 -m zipfile -l policy.zip
```

On Windows, use `py -3` in place of `python3`. The builder prints a manifest with rule counts and checksums. Choose your gateway software below to apply the files from `policy.zip`. For guided setup, open the matching source release alongside the AI skill and ask it to inspect your gateway first.

## Gateway compatibility

| Setup guide | How to apply the policy |
| --- | --- |
| [Mihomo on Linux or OpenWrt](docs/setup.md#mihomo-on-linux-or-openwrt) | Load the domain and IPv4 rule providers. Place their direct-routing rules above your final VPN rule. |
| [OpenVPN](docs/setup.md#openvpn) | Include `openvpn-routes.conf` in a client that accepts custom routes. Reconnect to apply them. |
| [WireGuard](docs/setup.md#wireguard) | Build with `--wireguard` to export IPv4 `AllowedIPs` for a single internet exit peer. Check local routes and client capacity before import. |
| [Astrill Smart Mode on Asuswrt-Merlin](docs/setup.md#astrill-smart-mode) | Keep Smart Mode’s China routes. Add split DNS and use the route helper to restore Microsoft sync exceptions after reconnect. |
| [dnsmasq on Merlin, OpenWrt or Linux](docs/setup.md#dnsmasq-on-merlin-openwrt-or-linux) | Install `split-dns.conf` for DNS. To split traffic as well, import `direct-ipv4.txt` into the gateway’s routing software. |

## How the split works

**Split DNS** sends lookups for listed domains to your domestic resolver. Use `--resolver ADDRESS` to choose that resolver. Other names use your existing default resolver.

**Routing** chooses how a connection reaches the returned address. The direct IPv4 list combines China allocations from APNIC with Microsoft’s Worldwide SharePoint **Optimize** prefixes for OneDrive for Business and SharePoint Online sync. Other IPv4 destinations, including sign-in traffic outside those ranges, follow your existing policy. Mihomo can also match a listed domain directly. IPv6 follows your gateway’s existing configuration.

## DNS profiles and router memory

With the VPN connected, check available memory before choosing a profile. The thresholds below apply to the dnsmasq installer and the Linux Mihomo activation helper.

| Profile | Domains sent to the domestic resolver | Minimum available RAM |
| --- | --- | --- |
| **Compact** (default) | `.cn`, `sharepoint.com` and `sharepointonline.com` | 32 MiB |
| **Full** (`--profile full`) | Compact coverage plus the accelerated domains from `dnsmasq-china-list` | 150 MiB |

Both profiles include the full China IPv4 route set. On a small router, start with compact DNS and measure available memory during the first reload. The DNS installer checks for duplicate includes and skips the restart when the policy is unchanged. [Memory checks and recovery](docs/setup.md#memory-and-recovery)

## Updates and optional settings

- **Automatic updates.** A build fetches current feeds over HTTPS and keeps the previous archive if a download fails. After a successful manual deployment, schedule the build and the reload for your gateway. [Refresh instructions](docs/setup.md#automatic-updates)
- **Microsoft sync.** Use `--no-m365` to omit the explicit SharePoint DNS and IPv4 exceptions.
- **Ad blocking.** A filtering resolver on the default path covers queries sent through it. To filter both paths, place an existing AdGuard Home or Pi-hole instance ahead of the split resolver. [Ad-blocking setup](docs/setup.md#optional-ad-blocking)

## Verification

From a device on your LAN, check a domestic site, an unlisted site and an actual Microsoft sync transfer. Confirm which interface carries each connection. To measure a speed change, compare the same site or file on the same client and VPN exit. [Verification checklist](docs/setup.md#verify-from-a-lan-client)

Linux CI checks DNS rollback and route changes in an isolated network and tests sample policies with native Mihomo, OpenVPN and WireGuard clients. Run `python3 -m unittest discover -s tests -v` for the local policy checks.

## Credits and license

**Felix Yan (felixonmars) and the dnsmasq-china-list contributors** maintain the accelerated domain list used by the full profile. Every full bundle includes their upstream license. APNIC supplies the IPv4 allocation data, and Microsoft supplies the Microsoft 365 endpoint data. The MIT license covers this project’s code and documentation. [Upstream China list](https://github.com/felixonmars/dnsmasq-china-list) · [Data credits and terms](NOTICE.md) · [MIT license](LICENSE)
