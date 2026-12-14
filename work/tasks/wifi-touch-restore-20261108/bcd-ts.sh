#!/usr/bin/env bash
# read-only: dump BCD objects and look for testsigning / nointegritychecks / winload options
set -u
MSYS_NO_PATHCONV=1 adb shell 'su -c "
  mkdir -p /mnt/espro
  mount | grep -q /mnt/espro || mount -o ro -t vfat /dev/block/by-name/esp /mnt/espro 2>&1 | tail -1
  ls /mnt/espro/EFI/Microsoft/Boot/BCD && cp -f /mnt/espro/EFI/Microsoft/Boot/BCD /data/local/tmp/BCD.esp
"' 2>&1 | tail -3
MSYS_NO_PATHCONV=1 adb pull /data/local/tmp/BCD.esp ./BCD.esp 2>&1 | tail -1
printf 'cd \Objects\nls\n' > bcd-objs.hiv
wsl.exe -d Ubuntu-24.04 -- bash -lc "cd /mnt/c/elish-pc/work/tasks/wifi-touch-restore-20261108 && hivexsh BCD.esp < bcd-objs.hiv" 2>&1 | tr -d '\r' | tail -20
