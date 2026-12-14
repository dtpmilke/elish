#!/bin/bash
# Print Start/ImagePath/Group for the given services in a SYSTEM hive.
# usage: hive-svc.sh <hive> svc1 svc2 ...
set -u
H="$1"; shift
CMD=$(mktemp)
: > "$CMD"
for s in "$@"; do
  printf 'cd \\\ncd ControlSet001\\Services\\%s\nlsval ImagePath\nlsval Start\nlsval Group\n' "$s" >> "$CMD"
  echo "### $s" >> /tmp/hdr
done
hivexsh -w "$H" < "$CMD" 2>&1
rm -f "$CMD" /tmp/hdr
