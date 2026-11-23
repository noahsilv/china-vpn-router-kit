#!/bin/sh
# Feed split-dns.conf on stdin. Place DIR outside every dnsmasq conf-dir.
set -eu
die() { echo "split DNS: $*" >&2; exit 1; }
[ "$#" -eq 2 ] || die "usage: install-dns.sh PRIVATE_DIR RESTART_EXECUTABLE < split-dns.conf"
dir=$1
restart=$2
case "$dir" in /*) ;; *) die "use an absolute private directory";; esac
[ -x "$restart" ] && [ -d "$dir" ] || die "missing directory or restart wrapper"
umask 077
lock="$dir/.dns-lock"
mkdir "$lock" || die "update in progress; inspect stale lock after a power loss"
trap 'rm -f "$lock/candidate" "$lock/previous"; rmdir "$lock"' EXIT
trap 'exit 1' HUP INT TERM
live="$dir/split-dns.conf"
[ ! -L "$live" ] || die "unexpected symlink"
if [ -e "$live" ]; then
    head -n 1 "$live" | grep -Eq '^# china-route-split (compact|full)$' || die "foreign DNS file"
fi
IFS= read -r header || die "missing profile"
case "$header" in
    '# china-route-split compact') minimum=32768; cap=32; bytes=16384 ;;
    '# china-route-split full') minimum=153600; cap=250010; bytes=25165824 ;;
    *) die "unknown policy header";;
esac
memory_check() {
    available=$(awk '$1=="MemAvailable:" {print $2}' /proc/meminfo)
    [ -n "$available" ] && [ "$available" -ge "$minimum" ] || die "need $minimum KiB MemAvailable"
}
memory_check
case "${DNS_MAIN:-}" in /*) ;; *) die "set DNS_MAIN to the running instance's root configuration";; esac
sh "$(dirname "$0")/check-includes.sh" "$DNS_MAIN" "$live" || die "DNS include audit failed"
printf '%s\n' "$header" > "$lock/candidate"
# Validate while streaming to flash. Bound input without holding the list in RAM.
LC_ALL=C awk -v cap="$cap" -v bytes="$bytes" '
    {total += length($0)+1}
    NR > cap || total > bytes || length($0)>300 || $0 !~ /^server=\/[a-z0-9.-]+\/[0-9.]+$/ {bad=1; exit 1}
    {print}
    END {if (bad || NR < 1) exit 1}
' >> "$lock/candidate" || die "invalid or oversized DNS input"
# A truncated stream can end on a valid line. Expect the builder's final count.
count=$(wc -l < "$lock/candidate")
case "${DNS_RULE_COUNT:-}" in ''|*[!0-9]*) die "numeric DNS_RULE_COUNT required";; esac
[ -n "${DNS_RULE_COUNT:-}" ] && [ "$count" -eq "$((DNS_RULE_COUNT + 1))" ] || die "DNS_RULE_COUNT mismatch"
if [ -f "$live" ] && cmp -s "$live" "$lock/candidate"; then
    echo "DNS unchanged"; exit 0
fi
dnsmasq --test --conf-file="$lock/candidate" || die "dnsmasq rejected candidate"
if [ -f "$live" ]; then cp "$live" "$lock/previous"; fi
memory_check
mv "$lock/candidate" "$live"
if "$restart"; then
    echo "DNS policy active"; exit 0
fi
if [ -f "$lock/previous" ]; then mv "$lock/previous" "$live"; else rm -f "$live"; fi
memory_check
"$restart" || die "previous file restored; DNS recovery needs attention"
die "restart failed; restored previous policy"
