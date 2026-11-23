#!/bin/sh
# Add the Microsoft exception to an existing IPv4 WAN bypass table.
set -eu
fail() { echo "sync routes: $*" >&2; exit 1; }
[ "$#" -eq 5 ] || fail "usage: sync-routes.sh TABLE WAN GATEWAY TUNNEL m365-ipv4.txt"
table=$1 wan=$2 gateway=$3 tunnel=$4 list=$5
case "$table" in ''|*[!0-9]*) fail "numeric policy table required";; esac
[ "$table" -ge 1 ] && [ "$table" -le 252 ] || fail "use a dedicated policy table (1..252)"
[ -f "$list" ] || fail "missing policy file"
ip link show dev "$tunnel" >/dev/null || fail "tunnel absent"
ip link show dev "$wan" >/dev/null || fail "WAN absent"
[ "$wan" != "$tunnel" ] || fail "WAN equals tunnel"
ip -4 rule show | grep -Eq "lookup $table([[:space:]]|$)" || fail "no active lookup rule for table"
# Require an existing direct route through the owner's chosen gateway.
ip -4 route show table "$table" | awk -v gw="$gateway" -v dev="$wan" '
    {for(i=1;i<=NF-3;i++) if ($i=="via" && $(i+1)==gw && $(i+2)=="dev" && $(i+3)==dev) ok=1}
    END {exit !ok}' || fail "WAN path does not match existing table"
lock="/tmp/china-route-split-$table.lock"
mkdir "$lock" || fail "update already running"
trap 'rm -f "$lock/wanted" "$lock/existing"; rmdir "$lock"' EXIT
trap 'exit 1' HUP INT TERM
# Copy once so a concurrent input refresh cannot change this reconciliation.
cp "$list" "$lock/wanted"
awk -F '[/ .]' '
    NF!=5 || $0!~/^[0-9.]+\/[0-9]+$/ || $5<8 || $5>32 || NR>128 {exit 1}
    {for(i=1;i<=4;i++) if ($i>255 || $i=="") exit 1}
' "$lock/wanted" || fail "invalid Microsoft prefix list"
# Protocol 242 in this specific table is reserved for this helper.
ip -4 route show table "$table" proto 242 > "$lock/existing"
while IFS= read -r prefix; do
    existing=$(ip -4 route show table "$table" exact "$prefix") || fail "cannot read prefix"
    if [ -z "$existing" ]; then
        ip -4 route add "$prefix" via "$gateway" dev "$wan" table "$table" proto 242
    else
        case " $existing " in *" via $gateway dev $wan "*) ;; *) fail "conflicting route for $prefix";; esac
    fi
done < "$lock/wanted"
while read -r prefix rest; do
    [ -n "$prefix" ] || continue
    case "$prefix" in */*) ;; *) prefix="$prefix/32";; esac
    grep -Fxq "$prefix" "$lock/wanted" || ip -4 route del "$prefix" table "$table" proto 242
done < "$lock/existing"
