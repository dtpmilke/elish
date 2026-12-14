#!/bin/bash
# For a list of Enum instance paths, report whether Service/Driver/DeviceDesc exist.
# usage: hive-bind.sh <hive>
set -u
H="$1"
CMD=$(mktemp)
{
  for p in \
    'ControlSet001\\Enum\\ROOT\\NVTBB\\0000' \
    'ControlSet001\\Enum\\ROOT\\ELISHNT\\0000' \
    'ControlSet001\\Enum\\ROOT\\ELISHBAT\\0000' \
    'ControlSet001\\Enum\\ROOT\\ELISHGPU\\0000' ; do
    printf 'cd \\\n'
    printf 'cd %s\n' "$p"
    printf 'lsval Service\n'
    printf 'lsval Driver\n'
    printf 'lsval DeviceDesc\n'
  done
} > "$CMD"
hivexsh -w "$H" < "$CMD" 2>&1 | sed -e 's/hex(1)://' | cut -c1-110
rm -f "$CMD"
