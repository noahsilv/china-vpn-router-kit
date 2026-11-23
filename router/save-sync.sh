#!/bin/sh
set -eu
[ "$#" -eq 6 ] || exit 2
dir=$1 expected=$2
shift 2
umask 077
stage=$(mktemp "$dir/.m365.XXXXXX")
trap 'rm -f "$stage"' EXIT
cat > "$stage"
actual=$(sha256sum "$stage")
[ "${actual%% *}" = "$expected" ] || { echo "transfer checksum mismatch" >&2; exit 1; }
# Serialize publication as well as route updates.
lock="$dir/.m365-lock"
mkdir "$lock" || exit 1
trap 'rm -f "$stage"; rmdir "$lock"' EXIT
sh "$dir/sync-routes.sh" "$@" "$stage"
if [ -f "$dir/m365-ipv4.txt" ] && cmp -s "$dir/m365-ipv4.txt" "$stage"; then exit 0; fi
mv "$stage" "$dir/m365-ipv4.txt"
