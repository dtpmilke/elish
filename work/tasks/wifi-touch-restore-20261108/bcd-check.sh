#!/usr/bin/env bash
# READ-ONLY: pull ESP BCD and list its Objects/Elements keys (bootsequence check).
set -u
D="$(cd "$(dirname "$0")" && pwd)"; cd "$D" || exit 1
DN="$(pwd -W)"
MSYS_NO_PATHCONV=1 adb shell 'su -c "
  mount | grep -q /mnt/esp || mount -t vfat -o ro /dev/block/sda35 /mnt/esp
  cp -f /mnt/esp/EFI/Microsoft/Boot/BCD /data/local/tmp/BCD.esp
  chmod 644 /data/local/tmp/BCD.esp
  sha256sum /data/local/tmp/BCD.esp
"' 2>&1
MSYS_NO_PATHCONV=1 adb pull /data/local/tmp/BCD.esp "$DN/BCD.esp" 2>&1
sha256sum "$D/BCD.esp"
printf 'cd \\Objects\nls\n' > bcd-objs.hiv
wsl.exe -d Ubuntu-24.04 -- bash -lc "cd /mnt/c/elish-pc/work/tasks/wifi-touch-restore-20261108 && hivexsh BCD.esp < bcd-objs.hiv" 2>&1 | sed 's/^/OBJ|/'
