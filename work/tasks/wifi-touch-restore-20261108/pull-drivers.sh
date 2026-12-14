#!/usr/bin/env bash
# READ-ONLY: collect elish/qc driver binaries off the Windows volume for signature analysis.
set -u
D="$(cd "$(dirname "$0")" && pwd)"; cd "$D" || exit 1
DN="$(pwd -W)"
OUT="$D/pull-drivers.log"; : > "$OUT"
say() { echo "$*" | tee -a "$OUT"; }

say "== stage on device"
MSYS_NO_PATHCONV=1 adb shell 'su -c "
  umount /mnt/winrw 2>/dev/null
  mkdir -p /mnt/winro /data/local/tmp/drv
  mount | grep -q /mnt/winro || /system_ext/bin/mount.ntfs -o ro /dev/block/sda36 /mnt/winro 2>&1 | tail -1
  rm -rf /data/local/tmp/drv; mkdir -p /data/local/tmp/drv
  cd /data/local/tmp/drv
  cp -f /mnt/winro/Windows/System32/drivers/elish*.sys* . 2>/dev/null
  cp -f /mnt/winro/Windows/System32/drivers/nvtbb*.sys* . 2>/dev/null
  cp -f /mnt/winro/Windows/System32/drivers/qcgpio*.sys* . 2>/dev/null
  cp -f /mnt/winro/Windows/System32/drivers/qctree*.sys* . 2>/dev/null
  cp -f /mnt/winro/Windows/System32/drivers/qcwlan*.sys* . 2>/dev/null
  ls -l | head -40
  tar cf /data/local/tmp/drv.tar . 2>/dev/null
  chmod 666 /data/local/tmp/drv.tar
  sha256sum /data/local/tmp/drv.tar
"' 2>&1 | tee -a "$OUT"

say "== pull"
MSYS_NO_PATHCONV=1 adb pull /data/local/tmp/drv.tar "$DN/drv.tar" 2>&1 | tail -1 | tee -a "$OUT"
mkdir -p drv && tar xf drv.tar -C drv 2>&1 | tee -a "$OUT"
say "== local inventory"
ls -l drv | tee -a "$OUT"
MSYS_NO_PATHCONV=1 adb shell 'su -c "umount /mnt/winro; echo UMOUNT_RO_DONE"' 2>&1 | tee -a "$OUT"
