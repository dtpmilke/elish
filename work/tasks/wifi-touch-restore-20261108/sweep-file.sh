#!/usr/bin/env bash
# Read-only sweep of StartOverride\0 + Start for the known driver set in hive $1.
set -u
D="$(cd "$(dirname "$0")" && pwd)"; cd "$D" || exit 1
HIVE="${1:-SYSTEM.cur}"
NAMES="atapi EhStorTcgDrv intelide nvdimm nvmedisk pci pciide pmem qcgpio_i QcTrEE_i scmbus storahci stornvme storvsc TPM vmbus vpci"
echo "hive: $HIVE"
for n in $NAMES; do
  printf 'cd \\ControlSet001\\Services\\%s\\StartOverride\nlsval 0\n' "$n" > "_q.hiv"
  sov=$(wsl.exe -d Ubuntu-24.04 -- bash -lc "cd /mnt/c/elish-pc/work/tasks/wifi-touch-restore-20261108 && hivexsh $HIVE < _q.hiv" 2>&1 | head -1 | tr -d '\r')
  printf 'cd \\ControlSet001\\Services\\%s\nlsval Start\n' "$n" > "_q.hiv"
  st=$(wsl.exe -d Ubuntu-24.04 -- bash -lc "cd /mnt/c/elish-pc/work/tasks/wifi-touch-restore-20261108 && hivexsh $HIVE < _q.hiv" 2>&1 | head -1 | tr -d '\r')
  printf '%-13s SO0=%-40s Start=%s\n' "$n" "$sov" "$st"
done
rm -f _q.hiv
