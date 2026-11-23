# Data credits

**China domain list.** Felix Yan (felixonmars) and the contributors to dnsmasq-china-list maintain the accelerated domain list used by the full profile. Copyright © 2013 Felix Yan. Upstream publishes it under WTFPL version 2. China VPN Router Kit reads the domain names, removes redundant child suffixes and generates rules for the selected resolver. The compact profile uses the built-in `.cn` rule. [Upstream project](https://github.com/felixonmars/dnsmasq-china-list) · [Original license and copyright notice](https://github.com/felixonmars/dnsmasq-china-list/blob/master/LICENSE)

**China IPv4 ranges.** APNIC supplies its delegated resource statistics. The builder selects allocated and assigned CN IPv4 records and combines adjoining ranges. Registration indicates allocation, which can differ from a server's physical location. APNIC disclaims responsibility for loss or damage arising from use of its reports. [APNIC reports](https://ftp.apnic.net/stats/apnic/) · [Conditions of use](https://ftp.apnic.net/stats/apnic/README.TXT)

**Microsoft 365.** Microsoft supplies the Worldwide endpoint service. The builder selects SharePoint entries in the Optimize category and exports their IPv4 prefixes. [Microsoft endpoint service](https://learn.microsoft.com/en-us/microsoft-365/enterprise/microsoft-365-ip-web-service?view=o365-worldwide)

The repository license covers the original project code and documentation. Upstream data retains its own terms.
