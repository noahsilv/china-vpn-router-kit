#!/bin/sh
# Example for a Linux gateway with Python and a systemd-managed Mihomo.
set -eu
cd /opt/china-route-split
state=/var/lib/china-route-split
mkdir -p "$state"
# A stable installation ID lets Microsoft identify this feed client.
if [ ! -s "$state/client-id" ]; then
    cat /proc/sys/kernel/random/uuid > "$state/client-id"
fi
python3 build.py --profile compact --client-id "$(cat "$state/client-id")" --output "$state/policy.zip"
python3 activate.py "$state/policy.zip" /etc/mihomo/china-route-split \
    /bin/sh -ec 'mihomo -t -d /etc/mihomo && systemctl restart mihomo && systemctl is-active --quiet mihomo'
