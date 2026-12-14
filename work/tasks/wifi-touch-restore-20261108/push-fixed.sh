#!/usr/bin/env bash
# Device write: replace SYSTEM hive with SYSTEM.fixed (StartOverride cleanup), with backup.
# Aborts on any failed check. Does NOT reboot.
set -u
D="$(cd "$(dirname "$0")" && pwd)"; cd "$D" || exit 1
DN="$(pwd -W)"
EXPECT=9eb7e8ed5e7906ba4c35f7e55d9dc8a11d088b8110194d4cd9f9a4cac2c0a477
OUT="$D/push.log"; : > "$OUT"
say() { echo "$*" | tee -a "$OUT"; }

# 0. local sanity
got=$(sha256sum SYSTEM.fixed | cut -d' ' -f1)
[ "$got" = "$EXPECT" ] || { say "ABORT: local SYSTEM.fixed hash $got != $EXPECT"; exit 1; }
say "local SYSTEM.fixed ok: $got"

# 1. hibernation / fast-startup check (read-only)
say "== hiberfil/fast-startup"
MSYS_NO_PATHCONV=1 adb shell 'su -c "ls -l /mnt/winro/hiberfil.sys 2>&1"' 2>&1 | tee -a "$OUT"

# 2. push file to staging
say "== push SYSTEM.fixed -> /data/local/tmp"
MSYS_NO_PATHCONV=1 adb push "$DN/SYSTEM.fixed" /data/local/tmp/SYSTEM.fixed 2>&1 | tee -a "$OUT"
dev=$(MSYS_NO_PATHCONV=1 adb shell 'su -c "sha256sum /data/local/tmp/SYSTEM.fixed"' 2>&1 | tr -d '\r' | cut -d' ' -f1)
say "device staging sha256: $dev"
[ "$dev" = "$EXPECT" ] || { say "ABORT: staging hash mismatch"; exit 1; }

# 3. remount win rw
say "== remount win rw"
MSYS_NO_PATHCONV=1 adb shell 'su -c "
  umount /mnt/winro 2>/dev/null
  mkdir -p /mnt/winrw
  mount | grep -q /mnt/winrw || /system_ext/bin/mount.ntfs -o rw /dev/block/sda36 /mnt/winrw || mount -t ntfs -o rw /dev/block/sda36 /mnt/winrw
  mount | grep winrw
  test -w /mnt/winrw/Windows/System32/config && echo WINRW_WRITABLE || echo WINRW_NOT_WRITABLE
"' 2>&1 | tee -a "$OUT"
grep -q WINRW_WRITABLE "$OUT" || { say "ABORT: win not mounted rw"; exit 1; }

# 4. backup + swap
say "== backup and swap"
MSYS_NO_PATHCONV=1 adb shell 'su -c "
  cd /mnt/winrw/Windows/System32/config || exit 1
  cp -f SYSTEM SYSTEM.pre-sofix4 && sync
  sha256sum SYSTEM.pre-sofix4
  cp -f /data/local/tmp/SYSTEM.fixed SYSTEM && sync
  sha256sum SYSTEM
  sync
"' 2>&1 | tee -a "$OUT"

# 5. unmount
say "== unmount"
MSYS_NO_PATHCONV=1 adb shell 'su -c "sync; umount /mnt/winrw; umount /mnt/esp 2>/dev/null; mount | grep -E \"winrw|esp|winro\"; echo DONE_UMOUNT"' 2>&1 | tee -a "$OUT"

say "== device SYSTEM hash after swap (expect $EXPECT)"
MSYS_NO_PATHCONV=1 adb shell 'su -c "
  mkdir -p /mnt/winchk && mount -t ntfs -o ro /dev/block/sda36 /mnt/winchk 2>/dev/null || /system_ext/bin/mount.ntfs -o ro /dev/block/sda36 /mnt/winchk
  sha256sum /mnt/winchk/Windows/System32/config/SYSTEM
  umount /mnt/winchk
"' 2>&1 | tee -a "$OUT"
