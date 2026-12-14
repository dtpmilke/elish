#!/bin/bash
# Dump all values of an Enum device instance node.
# usage: hive-enum.sh <hive> 'ControlSet001/Enum/ROOT/ELISHNT/0000'
set -u
H="$1"
P="$(printf '%s' "$2" | tr '/' '\\')"
CMD=$(mktemp)
{
  printf 'cd \\\n'
  printf 'cd %s\n' "$P"
  printf 'lsval\n'
  printf 'cd \\\n'
  printf 'cd %s\\LogConf\n' "$P"
  printf 'lsval\n'
} > "$CMD"
hivexsh -w "$H" < "$CMD" 2>&1
rm -f "$CMD"
