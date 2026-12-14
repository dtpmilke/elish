#!/usr/bin/env bash
# LOCAL ONLY: build SYSTEM.fixed from SYSTEM.cur (set StartOverride 0 for 16 services),
# then verify by re-reading the result. Touches no device.
set -eu
D="$(cd "$(dirname "$0")" && pwd)"; cd "$D"
cp -f SYSTEM.cur SYSTEM.fixed
wsl.exe -d Ubuntu-24.04 -- bash -lc "cd /mnt/c/elish-pc/work/tasks/wifi-touch-restore-20261108 && hivexsh -w SYSTEM.fixed < so-fix16.hiv" 2>&1 | sed 's/^/FIX|/'
echo "== size/hash"
ls -l SYSTEM.cur SYSTEM.fixed
sha256sum SYSTEM.cur SYSTEM.fixed
echo "== read-back of fixed"
bash sweep-file.sh SYSTEM.fixed
