# Router DNS domain snapshot — 2026-12-20

[mainland-dns-suffixes.txt](mainland-dns-suffixes.txt) contains 107,872 unique suffixes from the router export, one per line. It includes 255 entries attributed to the added Apple and Google lists: 164 Apple and 91 Google. This is a dated snapshot, not the kit's automatically refreshed policy.

SHA-256: `d4fa0b2ca46c2170e57923f382dc90465d2425859eb986f549f8b1c804879e9e`

## Separate service exceptions

The export carried these DNS exceptions separately from the suffix list. Private Relay exclusions take precedence over broader direct Apple domains. This archive is reference data only; do not paste it wholesale into a routing editor.

- Use mainland DNS: `sharepoint.com`, `sharepointonline.com`, `microsoftpersonalcontent.com`, `svc.ms`, `msocdn.com`, `icloud.com`, `icloud.com.cn`, `icloud-content.com`, `icloud-content.com.cn`, `icloud.apple.com`, `apple-cloudkit.com`, `apple-livephotoskit.com`, `apzones.com`, `gc.apple.com`, `iwork.apple.com`, `apple-dns.net`, `gdmf.apple.com`, `gdmf-ados.apple.com`, `smoot.apple.com`, `idmsa.apple.com`, `gsa.apple.com`, `account.apple.com`, `push.apple.com`.
- Use the default/VPN DNS for Private Relay: `mask.icloud.com`, `mask-h2.icloud.com`, `mask-api.icloud.com`, `mask.apple-dns.net`, `mask-h2.apple-dns.net`, `mask-api.apple-dns.net`, `mask-api.fe2.apple-dns.net`.

No credentials, device identifiers, private network names, IP routing ranges or router backup are included.

## Data credit

The base coverage is derived from [dnsmasq-china-list](https://github.com/felixonmars/dnsmasq-china-list), copyright © 2013 Felix Yan and contributors, distributed under the [upstream WTFPL v2 license](https://github.com/felixonmars/dnsmasq-china-list/blob/master/LICENSE).
