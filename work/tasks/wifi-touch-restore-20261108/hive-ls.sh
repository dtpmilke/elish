#!/bin/bash
# List subkeys of a path inside a SYSTEM hive. usage: hive-ls.sh <hive> <subkey-path>
set -u
H="$1"
P="$(printf '%s' "$2" | tr '/' '\\')"
CMD=$(mktemp)
{
  printf 'cd \\\n'
  printf 'cd %s\n' "$P"
  printf 'ls\n'
} > "$CMD"
hivexsh -w "$H" < "$CMD" 2>&1
rm -f "$CMD"
