#!/usr/bin/env bash
# READ-ONLY: pull C:\Users\Public\elishdiag.txt (fallback TEMP) off the Windows volume.
set -u
D="$(cd "$(dirname "$0")" && pwd)"; cd "$D" || exit 1
DN="$(pwd -W)"
OUT="$D/pull-diag.log"; : > "$OUT"
say() { echo "$*" | tee -a "$OUT"; }

say "== mount ro"
MSYS_NO_PATHCONV=1 adb shell 'su -c "
  umount /mnt/winrw 2>/dev/null
  mkdir -p /mnt/winro /data/local/tmp/diag
  mount | grep -q /mnt/winro || /system_ext/bin/mount.ntfs -o ro /dev/block/sda36 /mnt/winro 2>&1 | tail -2
  mount | grep winro
  ls -l /mnt/winro/Users/Public/elishdiag.txt 2>&1
  ls -l /mnt/winro/Windows/Temp/elishdiag.txt 2>&1
  ls -l /mnt/winro/Users/*/AppData/Local/Temp/elishdiag.txt 2>&1
"' 2>&1 | tee -a "$OUT"

say "== copy out"
MSYS_NO_PATHCONV=1 adb shell 'su -c "
  for f in /mnt/winro/Users/Public/elishdiag.txt /mnt/winro/Windows/Temp/elishdiag.txt /mnt/winro/Users/*/AppData/Local/Temp/elishdiag.txt; do
    if [ -f \"\$f\" ]; then cp -f \"\$f\" /data/local/tmp/diag/diag.txt; echo \"COPIED: \$f\"; fi
  done
  chmod 666 /data/local/tmp/diag/diag.txt 2>/dev/null
  sha256sum /data/local/tmp/diag/diag.txt 2>&1
"' 2>&1 | tee -a "$OUT"

say "== pull"
MSYS_NO_PATHCONV=1 adb pull /data/local/tmp/diag/diag.txt "$DN/elishdiag.txt" 2>&1 | tee -a "$OUT"
say "== local"
ls -l elishdiag.txt 2>&1 | tee -a "$OUT"
sha256sum elishdiag.txt 2>&1 | tee -a "$OUT"
MSYS_NO_PATHCONV=1 adb shell 'su -c "umount /mnt/winro; mount | grep -c winro; echo UMOUNT_RO_DONE"' 2>&1 | tee -a "$OUT"
