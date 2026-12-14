#!/usr/bin/env bash
# READ-ONLY: pull the fresh (this-boot) event log, setupapi log, SYSTEM hive and a driver/INF inventory.
set -u
D="$(cd "$(dirname "$0")" && pwd)"; cd "$D" || exit 1
DN="$(pwd -W)"
OUT="$D/pull-fresh.log"; : > "$OUT"
say() { echo "$*" | tee -a "$OUT"; }

say "== mount ro + inventory"
MSYS_NO_PATHCONV=1 adb shell 'su -c "
  umount /mnt/winrw 2>/dev/null
  mkdir -p /mnt/winro /data/local/tmp/fresh
  mount | grep -q /mnt/winro || /system_ext/bin/mount.ntfs -o ro /dev/block/sda36 /mnt/winro 2>&1 | tail -2
  W=/mnt/winro
  echo --- drivers elish/qc
  ls -l \$W/Windows/System32/drivers/ | grep -iE \"elish|qcgpio|qctree|qcwlan|qci2c|qcpep|qcspmi|nt36|novatek\" 
  echo --- inf oem count
  ls -1 \$W/Windows/INF/oem*.inf 2>/dev/null | wc -l
  echo --- inf files mentioning elish touch\n  grep -il \"novatek\\|NVTBB\\|elishnt\" \$W/Windows/INF/oem*.inf 2>/dev/null
  echo --- inf files mentioning wlan
  grep -il \"qcwlan\\|VEN_17CB\" \$W/Windows/INF/oem*.inf 2>/dev/null
  echo --- timestamps
  ls -l \$W/Windows/System32/winevt/Logs/System.evtx \$W/Windows/INF/setupapi.dev.log \$W/Windows/System32/config/SYSTEM
  echo --- sizes
  du -h \$W/Windows/System32/winevt/Logs/System.evtx
  cp -f \$W/Windows/System32/winevt/Logs/System.evtx /data/local/tmp/fresh/System.fresh.evtx
  cp -f \$W/Windows/INF/setupapi.dev.log /data/local/tmp/fresh/setupapi.fresh.log
  cp -f \$W/Windows/System32/config/SYSTEM /data/local/tmp/fresh/SYSTEM.fresh
  chmod 666 /data/local/tmp/fresh/*
  sha256sum /data/local/tmp/fresh/*
"' 2>&1 | tee -a "$OUT"

say "== pull"
for f in System.fresh.evtx setupapi.fresh.log SYSTEM.fresh; do
  MSYS_NO_PATHCONV=1 adb pull "/data/local/tmp/fresh/$f" "$DN/$f" 2>&1 | tail -1 | tee -a "$OUT"
done
say "== local hashes"
sha256sum System.fresh.evtx setupapi.fresh.log SYSTEM.fresh 2>&1 | tee -a "$OUT"
MSYS_NO_PATHCONV=1 adb shell 'su -c "umount /mnt/winro; echo UMOUNT_RO_DONE"' 2>&1 | tee -a "$OUT"
