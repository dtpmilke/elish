#!/bin/bash
# Dump the WLAN PCI instance node from the fresh SYSTEM hive (path hardcoded to dodge & quoting).
set -u
H="$1"
CMD=$(mktemp)
{
  printf 'cd \\\n'
  printf 'cd ControlSet001\\Enum\\PCI\\VEN_17CB&DEV_1101&SUBSYS_010817CB&REV_01\n'
  printf 'ls\n'
  printf 'cd \\\n'
  printf 'cd ControlSet001\\Enum\\PCI\\VEN_17CB&DEV_1101&SUBSYS_010817CB&REV_01\\4&354dc085&0&0000\n'
  printf 'lsval\n'
} > "$CMD"
hivexsh -w "$H" < "$CMD" 2>&1
rm -f "$CMD"
