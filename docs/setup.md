# Gateway setup

Start from a working VPN connection and a local management session. Save the current DNS and VPN configuration locally. Record the router’s resolver, WAN gateway, VPN device, IPv4 policy rules and IPv6 path. Keep provider credentials and configuration backups on your own machine.

## Mihomo on Linux or OpenWrt

1. Merge [the example](../examples/mihomo.yaml) into your active configuration. Keep your existing outbound groups, bootstrap DNS and final VPN rule. Put the new rules below management, LAN and owner-defined exceptions, and above the final VPN rule. If you changed the domestic resolver in the builder, change the example’s resolver too.
2. Find the service’s actual home directory. The sample uses `/etc/mihomo`. Keep the rule files inside this directory so the service can read them. Preserve the existing configuration as a separate backup.
3. On a Linux gateway with Python, run the following after building `policy.zip`. The quoted command first tests the merged configuration, then restarts the service. On OpenWrt, substitute the installed package’s check, reload and health commands. A frontend that regenerates YAML needs its persistent override mechanism.
4. Run the LAN checks below. If a first installation fails, restore your saved configuration and restart the service. Later failed reloads switch the policy pointer back and retry the service command.

```sh
python3 activate.py policy.zip /etc/mihomo/china-route-split \
  /bin/sh -ec 'mihomo -t -d /etc/mihomo && systemctl restart mihomo && systemctl is-active --quiet mihomo'
```

An OpenWrt appliance without Python can receive the two generated text files from a computer. On the computer, extract the archive into a fresh directory with `python3 -m zipfile -e policy.zip extracted`. Stage both files together under the Mihomo home on the appliance and point the two provider paths there. Check memory and validate the configuration before reloading. Keep the previous pair until the client tests pass. [Mihomo DNS](https://wiki.metacubex.one/en/config/dns/) · [Rule providers](https://wiki.metacubex.one/en/config/rule-providers/)

## dnsmasq on Merlin, OpenWrt or Linux

The DNS helper installs one file. It preserves the default upstream DNS chosen by your VPN. Run the sender on a computer with Python and OpenSSH. The router needs a POSIX shell, standard BusyBox utilities, dnsmasq and a writable private directory.

1. Choose a persistent directory outside all dnsmasq include directories. Examples are `/jffs/china-route-split` on Merlin and `/etc/china-route-split` on Linux or OpenWrt. Create the directory, copy the four files from `router/` into it, and initialize `split-dns.conf` there with the single comment `# china-route-split compact`. Keep the directory writable only by the administrator.
2. Add exactly one `conf-file=/absolute/path/to/split-dns.conf` directive through the firmware’s persistent customization. On Merlin, append the directive to `/jffs/configs/dnsmasq.conf.add`. On Linux, use the existing root configuration or one already loaded drop-in. On OpenWrt, use a drop-in in the selected instance’s configured `confdir`. Back up the edited file first. Regenerate the service config and check it includes the new directive.
3. Find the actual root configuration for that dnsmasq process. On OpenWrt it is often a generated, instance-specific file under `/var/etc`. Check `ps` or `/proc/PID/cmdline` for the active `-C` option and extra command-line includes. The include audit follows file-based includes. Additional include directories passed on the command line need inspection as well.
4. Put an executable restart wrapper in the private directory. It should restart this DNS instance and return success only after a local test lookup succeeds. Test it with the baseline configuration. Example service commands are `service restart_dnsmasq` on Merlin, `/etc/init.d/dnsmasq restart` on OpenWrt and `systemctl restart dnsmasq` on Linux. Allow time for firmware services to become ready.
5. Configure a local SSH host alias such as `home-router`, verify its host key and run the sender. Substitute the directory and config path from your router. The example assumes the restart wrapper is called `restart-dns`.

```sh
python3 send.py policy.zip home-router /jffs/china-route-split dns \
  /etc/dnsmasq.conf /jffs/china-route-split/restart-dns
```

If the include audit finds an old domain list, duplicate directory, dynamic include or `all-servers`, inspect the existing setup before continuing. An existing proxy plugin may own the resolver. Use its native integration when it does. [Merlin custom configuration](https://github.com/RMerl/asuswrt-merlin.ng/wiki/Custom-config-files) · [OpenWrt DNS configuration](https://openwrt.org/docs/guide-user/base-system/dhcp)

## OpenVPN

Extract the bundle on the controller and inspect `openvpn-routes.conf`. In a client that accepts OpenVPN custom directives, add `config /absolute/path/to/openvpn-routes.conf`. Each route uses `net_gateway`, the gateway from before the tunnel came up. Keep the existing default-tunnel policy. Check that your platform supports `net_gateway` and can handle the route count. Mark-based routing and VPN kill switches may take precedence. Use the split-DNS adapter separately.

To refresh, build a new bundle, stage the include beside the active file and rename it into place after validation. Reconnect the client during a quiet period. Reverting uses the previous include and another reconnect. [OpenVPN manual](https://openvpn.net/community-docs/community-articles/openvpn-2-6-manual.html)

## WireGuard

For a single Internet exit peer, `python3 build.py --wireguard` also writes `wireguard-allowed-ips.txt` inside the archive. It contains the IPv4 space that should enter the tunnel. China and Microsoft sync prefixes, private LANs and the listed special-use ranges are omitted. Add `--wg-local 198.51.100.7/32` with your actual public endpoint address when it needs its own direct route. Add the option again for any owner-defined direct networks. Restore required tunnel-internal prefixes deliberately.

Use this export only with a frontend that installs routes from `AllowedIPs`. Review the generated size before importing it as the IPv4 portion of the exit peer’s allowed destinations. Preserve the intended IPv6 policy separately. Multi-peer, site-to-site and mobile clients require their own route review. Thousands of disjoint prefixes may exceed an embedded client’s limits. A gateway running Mihomo can use the direct CIDR provider with its existing WireGuard outbound instead. Roll back by restoring the original peer configuration. [WireGuard routing](https://www.wireguard.com/#cryptokey-routing)

## Astrill Smart Mode

Let Smart Mode maintain its existing China IP table. Use `ip -4 rule show` and `ip -4 route show table TABLE` to identify the active bypass table, WAN device and gateway. Verify the tunnel interface from the connected router. The helper requires a numeric, non-system table with an existing route over that WAN path. Reserve protocol 242 in that table for this helper and check that it is unused on first installation.

Send the Microsoft exception after connecting. Replace every capitalized argument with a value you verified. The router needs `ip` with policy table, exact-prefix and protocol filters, plus `sha256sum`.

```sh
python3 send.py policy.zip home-router /jffs/china-route-split m365 TABLE WAN GATEWAY TUNNEL
```

Smart Mode may rebuild its table when it reconnects. Call the following from the existing reconnect hook, or use a five-minute router cron job. Preserve any existing hook commands. Use the actual values and an absolute path to the persisted prefix file.

```sh
sh /jffs/china-route-split/sync-routes.sh TABLE WAN GATEWAY TUNNEL /jffs/china-route-split/m365-ipv4.txt
```

The helper leaves matching provider routes in place and removes obsolete routes bearing the reserved protocol. To withdraw the exceptions, remove the reconnect job and send a new bundle built with `--no-m365` while the tunnel is connected.

## Optional ad blocking

For the fallback path only, select AdGuard DNS’s default filtering service in your VPN or DNS frontend. Its IPv4 servers are `94.140.14.14` and `94.140.15.15`. Route the upstream through the tunnel and confirm which resolver answers. Domestic split queries use the domestic resolver and skip this filter. Revert by restoring the former upstream. [AdGuard DNS addresses](https://adguard-dns.io/en/public-dns.html)

For filtering on both paths, put an existing AdGuard Home or Pi-hole instance in front of the split resolver. Advertise the filter’s LAN address to clients through DHCP, and set its upstream to the router’s split resolver. Check that the router does not forward back to the filter. Test a domain from your enabled blocklist and check the filter’s query log. Clients using their own encrypted DNS may bypass LAN filtering. [AdGuard Home](https://github.com/AdguardTeam/AdGuardHome) · [Pi-hole](https://docs.pi-hole.net/)

## Automatic updates

Test one manual refresh before scheduling. The [Linux example](../examples/refresh-mihomo.sh) builds compact rules and activates them only after a successful fetch. Set its directories and service commands for the installation. For a system crontab on a matching gateway, this entry runs at 05:30 local time on the first and fifteenth of each month:

```cron
30 5 1,15 * * root /bin/sh /opt/china-route-split/examples/refresh-mihomo.sh
```

For dnsmasq or Astrill, schedule a script on the controller with the same interval. Run `build.py` followed by the applicable `send.py` commands under `set -e`, using absolute paths and a verified SSH alias. A stable, locally generated UUID can be passed through `--client-id` for Microsoft’s endpoint service. Keep the controller on for the scheduled run. For native OpenVPN and WireGuard, schedule the build and apply the route export with the client’s supported reload method.

## Memory and recovery

Measure `MemAvailable` with the VPN connected. The helpers require 32 MiB available for compact DNS or Mihomo, and 150 MiB for full mode. These are admission thresholds. Actual peak usage depends on firmware, other add-ons and whether old and new processes overlap. Check persistent free space for the active file, candidate and rollback copy. A RAM-backed directory counts against available memory.

During the first update, monitor from a second local session. Check uptime and the minimum available memory across restart and reconnect. If headroom is small, keep compact mode or move the DNS service to another device. The IP route exports can still be large in compact mode.

The DNS helper stages files outside loaded directories, checks the rule count, tests syntax and swaps one file. A failed restart restores the previous file. For manual removal, remove the explicit include, restore the original DNS settings and restart the instance. For Mihomo, restore the prior configuration or bundle and validate it before reloading. Remove the refresh job when uninstalling. An interrupted update can leave a lock directory. Confirm the updater has exited before clearing that specific lock.

## Verify from a LAN client

| Check | Evidence to collect |
| --- | --- |
| Domestic name | Query a listed name through the LAN resolver. Confirm the domestic upstream and WAN egress for its returned IPv4 address. |
| Default path | Open a site outside both lists. Confirm your VPN policy handles its connection and DNS. Use a client traffic log or capture at the gateway. |
| Microsoft sync | Open a file in an authorized SharePoint or OneDrive for Business account. Check the actual destination against `m365-ipv4.txt` and observe WAN egress. Check sign-in separately. |
| Tunnel down and IPv6 | From a local session, disconnect and test both DNS paths, IPv4 and IPv6. The gateway’s firewall determines fail-closed behavior. Restore the tunnel and repeat. |
| Speed and recovery | Compare the same site or file, client and VPN exit before and after. Record lookup time, transfer time and available RAM. Repeat after reconnect and reboot. |

A successful DNS query establishes only name resolution. For policy routing, inspect the forwarded client flow, including its ingress interface and firewall mark when applicable. A router-originated `ip route get` can follow a different path.
