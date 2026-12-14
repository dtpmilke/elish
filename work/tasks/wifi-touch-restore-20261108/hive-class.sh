#!/bin/bash
# Read-only probe: do the driver-instance records referenced by the stripped Enum nodes still exist?
# usage: hive-class.sh <hive>
set -u
H="$1"
CMD=$(mktemp)
{
  printf 'cd \\\n'
  printf 'cd ControlSet001\\Control\\Class\\{745a17a0-74d3-11d0-b6fe-00a0c90f57da}\n'
  printf 'ls\n'
  printf 'cd \\\n'
  printf 'cd ControlSet001\\Control\\Class\\{745a17a0-74d3-11d0-b6fe-00a0c90f57da}\\0001\n'
  printf 'lsval InfPath\n'
  printf 'lsval Service\n'
  printf 'lsval DriverDesc\n'
  printf 'cd \\\n'
  printf 'cd ControlSet001\\Control\\Class\\{4d36e972-e325-11ce-bfc1-08002be10318}\n'
  printf 'ls\n'
  printf 'cd \\\n'
  printf 'cd ControlSet001\\Control\\Class\\{4d36e972-e325-11ce-bfc1-08002be10318}\\0009\n'
  printf 'lsval InfPath\n'
  printf 'lsval Service\n'
  printf 'lsval DriverDesc\n'
} > "$CMD"
hivexsh -w "$H" < "$CMD" 2>&1
rm -f "$CMD"
