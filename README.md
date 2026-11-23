# China VPN Router Kit

Keep domestic traffic on your local connection in China and send other traffic through the VPN you already use. A Chinese site can load faster when its DNS lookup finds a nearby CDN and its traffic avoids an overseas round trip. Your ISP, VPN exit and the site determine the gain.

The full DNS profile uses **dnsmasq-china-list**, maintained by **Felix Yan (felixonmars) and its contributors**. Their work identifies domains that benefit from a Chinese resolver, including sites outside `.cn`. Every full policy bundle includes the upstream license. [China list](https://github.com/felixonmars/dnsmasq-china-list) · [Data credits](NOTICE.md)

## Where the traffic goes

| Destination | DNS | IPv4 traffic |
| --- | --- | --- |
| Domestic site | A listed name goes to your domestic resolver | CN address ranges go directly through the WAN |
| OneDrive for Business and SharePoint Online | The two SharePoint suffixes use domestic DNS | Microsoft’s Worldwide SharePoint **Optimize** prefixes bypass the tunnel |
| Other sites and Microsoft sign-in | Your existing default resolver | Your existing VPN policy |

DNS selects an address. Routing selects the path to that address. A domestic answer alone cannot move a file transfer off the VPN. Mihomo can also send a listed domain directly when it knows the name. The IP-only adapters make their decision from the resolved address. IPv6 follows your existing configuration throughout.

## Pick an integration

| What you already run | Use | Update behavior |
| --- | --- | --- |
| Mihomo on a Linux gateway or compatible OpenWrt installation | Domain and IP rule providers with your existing outbound group | Paired rule files switch together. A Linux refresh example rebuilds and reloads them. |
| OpenVPN with custom client directives | A route include using the pre-VPN gateway, plus split DNS | New IP routes take effect at client restart. |
| WireGuard with one Internet exit peer | An optional IPv4 `AllowedIPs` export, plus split DNS | Import after reviewing peer, LAN and IPv6 routes. Check the client's route capacity first. |
| Astrill Smart Mode on Asuswrt-Merlin | Keep its China routes. Add split DNS and the Microsoft route helper. | The helper can restore exceptions after reconnect. |
| Another Linux router running dnsmasq | Install split DNS and import the CIDR file into its existing destination-routing facility | DNS alone leaves the traffic path as configured. |

Start with the integration that matches the software on your gateway. Stock routers that cannot import routes or configure DNS need a separate capable gateway. The firmware guides cover setup, checks and removal. [Gateway setup](docs/setup.md)

## Try a build

On a computer with Python 3.10 or newer, run these commands from the downloaded repository. They produce a local archive for inspection. They do not contact your router.

```sh
python3 build.py --output policy.zip
python3 -m zipfile -l policy.zip
```

The default **compact** profile sends `.cn`, `sharepoint.com` and `sharepointonline.com` to the domestic resolver. It keeps the full China IPv4 route set. For Chinese sites under other suffixes, build with `--profile full`. Use `--no-m365` to omit the explicit Microsoft exceptions or `--resolver ADDRESS` to choose your domestic resolver. On Windows, use `py -3` in place of `python3`.

The builder fetches current APNIC and Microsoft data over HTTPS. Full mode also fetches the accelerated domain list and license. It validates the inputs before replacing the archive. A failed download leaves the previous archive in place. The manifest records counts and checksums.

## Small routers and ad blocking

Compile on a computer if router RAM is tight. Start with compact DNS. The DNS installer checks available memory, inspects the active include tree for a second copy, and skips the restart when the file is unchanged. Full mode requires 150 MiB available before loading. Route count has a separate cost, especially for native WireGuard. Test the first reload with the tunnel connected. [Memory and recovery](docs/setup.md#memory-and-recovery)

Optional DNS ad blocking can use a filtering resolver on the default path, or an existing LAN filter ahead of split DNS to cover both paths. The latter lets a small router leave blocklist storage to another device. [Ad blocking](docs/setup.md#optional-ad-blocking)

## Set it up with an AI assistant

Download the skill and open this repository alongside it. Ask the assistant to inspect your gateway and choose the smallest suitable profile. It will guide you through backup, deployment, path verification and rollback. [Download the setup skill](dist/china-route-split.skill)

## Verification and license

Run `python3 -m unittest discover -s tests -v` for the policy checks. Linux CI exercises DNS rollback and route changes in an isolated network. It also checks a sample policy with native Mihomo, OpenVPN and WireGuard clients. Hardware, firmware builds, IPv6 behavior and speed need a check on the target connection. [Verification steps](docs/setup.md#verify-from-a-lan-client) · [Project license](LICENSE)
