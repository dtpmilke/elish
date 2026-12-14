#!/bin/bash
# Dump service start types + root-enumerated device instances from a SYSTEM hive via hivexsh.
# usage: hive-dump2.sh <hive-path>
set -u
H="$1"
SVCS="elishnt elishpcie elishgpu elishdod elishsleepst elishtsens elishusb elishepss elishaud nvtbb qcgpio_i QcTrEE_i qcwlan qcgpio qctree qcpep"
CMD=/tmp/hivecmds.$$
: > "$CMD"
for s in $SVCS; do
  printf 'cd \\\ncd ControlSet001\\Services\\%s\nlsval\n' "$s" >> "$CMD"
  printf -- '--- %s\n' "$s" >&2
done
printf 'cd \\\ncd Enum\\ROOT\nls\ncd \\\ncd Enum\\PCI\nls\n' >> "$CMD"
hivexsh -w "$H" < "$CMD" 2>&1
rm -f "$CMD"
