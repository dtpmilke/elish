#!/usr/bin/env bash
# DEVICE WRITE (small): install a one-shot diagnostic that runs at logon and writes
# C:\elishdiag.txt. Revert = delete the two files (see uninstall-diag.sh).
set -u
D="$(cd "$(dirname "$0")" && pwd)"; cd "$D" || exit 1
DN="$(pwd -W)"
OUT="$D/install-diag.log"; : > "$OUT"
say() { echo "$*" | tee -a "$OUT"; }

P1="$(sha256sum elishdiag.ps1 | cut -d' ' -f1)"
say "local elishdiag.ps1 sha256: $P1"

say "== mount rw"
MSYS_NO_PATHCONV=1 adb shell 'su -c "
  mkdir -p /mnt/winrw
  umount /mnt/winro 2>/dev/null
  if mount | grep -q /mnt/winrw; then echo already_rw; else
    /system_ext/bin/mount.ntfs -o rw /dev/block/sda36 /mnt/winrw 2>&1 | tail -2
  fi
  if ! test -w /mnt/winrw/Windows/System32; then
    echo == clearing dirty flag
    umount /mnt/winrw 2>/dev/null
    fsck.ntfs -d /dev/block/sda36 2>&1 | tail -3
    /system_ext/bin/mount.ntfs -o rw /dev/block/sda36 /mnt/winrw 2>&1 | tail -2
  fi
  mount | grep winrw
  test -w /mnt/winrw && echo WINRW_WRITABLE || echo WINRW_NOT_WRITABLE
"' 2>&1 | tee -a "$OUT"
grep -q WINRW_WRITABLE "$OUT" || { say "need fsck.ntfs -d first (see log)"; exit 1; }

say "== push ps1+bat"
MSYS_NO_PATHCONV=1 adb push "$DN/elishdiag.ps1" /data/local/tmp/elishdiag.ps1 >> "$OUT" 2>&1
MSYS_NO_PATHCONV=1 adb push "$DN/elishdiag.bat" /data/local/tmp/elishdiag.bat >> "$OUT" 2>&1

say "== install"
MSYS_NO_PATHCONV=1 adb shell 'su -c "
  set -e
  cp -f /data/local/tmp/elishdiag.ps1 /mnt/winrw/elishdiag.ps1
  cp -f /data/local/tmp/elishdiag.bat /mnt/winrw/elishdiag.bat
  SU=\"/mnt/winrw/ProgramData/Microsoft/Windows/Start Menu/Programs/Startup\"
  test -d \"\$SU\" || { echo NO_STARTUP_DIR; exit 1; }
  cp -f /data/local/tmp/elishdiag.bat \"\$SU/elishdiag.bat\"
  ls -l /mnt/winrw/elishdiag.ps1 \"\$SU\"
  echo ---bat---
  cat \"\$SU/elishdiag.bat\"
  echo ---hashes---
  sha256sum /mnt/winrw/elishdiag.ps1 \"\$SU/elishdiag.bat\"
  sync
"' 2>&1 | tee -a "$OUT"

say "== unmount"
MSYS_NO_PATHCONV=1 adb shell 'su -c "sync; umount /mnt/winrw; mount | grep -E \"winrw|winro\"; echo UMOUNT_DONE"' 2>&1 | tee -a "$OUT"
say "expected ps1 sha256: $P1"
