#!/bin/sh
# Inspect the running instance's root configuration before a DNS deployment.
set -eu
[ "$#" -eq 2 ] || { echo "usage: check-includes.sh EFFECTIVE_CONFIG POLICY_FILE" >&2; exit 1; }
policy=$2
work=$(mktemp -d)
trap 'rm -f "$work/seen" "$work/count" "$work"/refs.*; rmdir "$work"' EXIT
touch "$work/seen" "$work/count"
scan() (
    file=$1 depth=$2
    [ "$depth" -lt 32 ] || { echo "configuration nesting too deep" >&2; exit 1; }
    if [ "$file" = "$policy" ]; then echo hit >> "$work/count"; exit 0; fi
    [ -f "$file" ] || { echo "missing included file: $file" >&2; exit 1; }
    real=$(readlink -f "$file")
    if grep -Fxq "$real" "$work/seen"; then echo "duplicate include: $file" >&2; exit 1; fi
    echo "$real" >> "$work/seen"
    refs="$work/refs.$depth"
    awk '
        /^[[:space:]]*#/ {next}
        {gsub(/^[[:space:]]+|[[:space:]]+$/, "")}
        /^(all-servers|conf-script=|servers-file=)/ {bad=1}
        /^server=\/(cn|baidu.com)\// {bad=1}
        /^server=\// {domains++}
        /^conf-(file|dir)=/ {print}
        END {if (bad || domains>10000) {print "inspect competing DNS rules or dynamic includes" > "/dev/stderr"; exit 1}}
    ' "$file" > "$refs" || exit 1
    while IFS= read -r entry; do
        value=${entry#*=}
        case "$value" in /*) ;; *) echo "relative DNS include needs review" >&2; exit 1;; esac
        case "$entry" in
          conf-file=*) scan "$value" "$((depth+1))" ;;
          conf-dir=*)
            dir=${value%%,*}
            case "$value" in
                "$dir") suffix="" ;;
                "$dir",\*.*) suffix=${value#*,\*}
                    case "$suffix" in *','*|*'*'*) echo "unsupported include filter" >&2; exit 1;; esac ;;
                *) echo "unsupported include filter: inspect manually" >&2; exit 1 ;;
            esac
            # A second load can arise on the first deployment, before the file exists.
            if [ "$(readlink -f "$dir")" = "$(readlink -f "$(dirname "$policy")")" ]; then
                echo "policy directory is also loaded by conf-dir" >&2; exit 1
            fi
            for child in "$dir"/*"$suffix"; do
                [ -f "$child" ] || continue
                case "${child##*/}" in *~|\#*\#) continue;; esac
                scan "$child" "$((depth+1))"
            done ;;
        esac
    done < "$refs"
)
scan "$1" 0
[ "$(wc -l < "$work/count")" -eq 1 ] || { echo "expected one explicit policy include" >&2; exit 1; }
