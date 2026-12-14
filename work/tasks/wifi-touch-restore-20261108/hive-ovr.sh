#!/bin/bash
# Print StartOverride values (if any) for a list of services.
# usage: hive-ovr.sh <hive> svc...
set -u
H="$1"; shift
CMD=$(mktemp)
{
  for s in "$@"; do
    printf 'cd \\\n'
    printf 'cd ControlSet001\\Services\\%s\\StartOverride\n' "$s"
    printf 'lsval\n'
  done
} > "$CMD"
hivexsh -w "$H" < "$CMD" 2>&1
rm -f "$CMD"
