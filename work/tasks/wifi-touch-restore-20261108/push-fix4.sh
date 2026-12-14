#!/usr/bin/env bash
# DEVICE WRITE: replace C:\Windows\System32\config\SYSTEM with SYSTEM.fix4 (restored Enum bindings
# for ROOT\NVTBB and the QCA639x PCI node), clearing registry transaction logs. Does NOT reboot.
# Revert: SYSTEM.pre-fix4 + SYSTEM.LOG1.pre-fix4 + SYSTEM.LOG2.pre-fix4.
set -u
D="$(cd "$(dirname "$0")" && pwd)"; cd "$D" || exit 1
DN="$(pwd -W)"
EXPECT=b229c74950d5aacf92efef7e39220298f8598501f17629007f2ca50f68dbde4c
OUT="$D/push-fix4.log"; : > "$OUT"
say() { echo "$*" | tee -a "$OUT"; }

got=$(sha256sum SYSTEM.fix4 | cut -d' ' -f1)
[ "$got" = "$EXPECT" ] || { say "ABORT: local SYSTEM.fix4 hash $got != $EXPECT"; exit 1; }
say "local SYSTEM.fix4 ok: $got"

say "== push"
MSYS_NO_PATHCONV=1 adb push "$DN/SYSTEM.fix4" /data/local/tmp/SYSTEM.fix4 2>&1 | tee -a "$OUT"
dev=$(MSYS_NO_PATHCONV=1 adb shell 'su -c "sha256sum /data/local/tmp/SYSTEM.fix4"' 2>&1 | tr -d '\r' | cut -d' ' -f1)
say "device staging sha256: $dev"
[ "$dev" = "$EXPECT" ] || { say "ABORT: staging hash mismatch"; exit 1; }

say "== mount rw"
MSYS_NO_PATHCONV=1 adb shell 'su -c "
  umount /mnt/winro 2>/dev/null
  mkdir -p /mnt/winrw
  mount | grep -q /mnt/winrw || /system_ext/bin/mount.ntfs -o rw /dev/block/sda36 /mnt/winrw 2>&1 | tail -1
  if ! test -w /mnt/winrw/Windows/System32/config; then
    umount /mnt/winrw 2>/dev/null; fsck.ntfs -d /dev/block/sda36 2>&1 | tail -3
    /system_ext/bin/mount.ntfs -o rw /dev/block/sda36 /mnt/winrw 2>&1 | tail -1
  fi
  test -w /mnt/winrw/Windows/System32/config && echo WINRW_WRITABLE || echo WINRW_NOT_WRITABLE
"' 2>&1 | tee -a "$OUT"
grep -q WINRW_WRITABLE "$OUT" || { say "ABORT: win not rw"; exit 1; }

say "== backup + swap"
MSYS_NO_PATHCONV=1 adb shell 'su -c "
  cd /mnt/winrw/Windows/System32/config || exit 1
  cp -f SYSTEM SYSTEM.pre-fix4 && cp -f SYSTEM.LOG1 SYSTEM.LOG1.pre-fix4 2>/dev/null; cp -f SYSTEM.LOG2 SYSTEM.LOG2.pre-fix4 2>/dev/null; sync
  echo --- before:; sha256sum SYSTEM
  ls -l SYSTEM.LOG1 SYSTEM.LOG2 2>/dev/null
  cp -f /data/local/tmp/SYSTEM.fix4 SYSTEM && sync
  rm -f SYSTEM.LOG1 SYSTEM.LOG2 && sync
  echo --- after:; sha256sum SYSTEM; ls -l SYSTEM.LOG1 SYSTEM.LOG2 2>/dev/null || echo NO_LOGS
"' 2>&1 | tee -a "$OUT"

say "== unmount + read-back"
MSYS_NO_PATHCONV=1 adb shell 'su -c "
  sync; umount /mnt/winrw
  mkdir -p /mnt/winchk
  mount | grep -q /mnt/winchk || /system_ext/bin/mount.ntfs -o ro /dev/block/sda36 /mnt/winchk 2>&1 | tail -1
  sha256sum /mnt/winchk/Windows/System32/config/SYSTEM
  ls -l /mnt/winchk/Windows/System32/config/SYSTEM.LOG1 2>/dev/null || echo LOG1_ABSENT
  umount /mnt/winchk; echo DONE_UMOUNT
"' 2>&1 | tee -a "$OUT"
say "expected on device: $EXPECT"
