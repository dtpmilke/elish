#!/usr/bin/env bash
# Read-only: mount win volume ro, stage SYSTEM hive copies, pull to PC.
# No writes to the tablet partition. Root via Magisk su.
set -u
D="$(cd "$(dirname "$0")" && pwd)"
cd "$D" || exit 1
OUT="$D/pull.log"
: > "$OUT"
say() { echo "$*" | tee -a "$OUT"; }

say "== stage 1: mount win ro =="
MSYS_NO_PATHCONV=1 adb shell 'su -c "
  mkdir -p /mnt/winro
  mount | grep -q \"/mnt/winro\" || /system_ext/bin/mount.ntfs -o ro /dev/block/sda36 /mnt/winro || mount -t ntfs -o ro /dev/block/sda36 /mnt/winro
  mount | grep winro
  ls -l /mnt/winro/Windows/System32/config/SYSTEM /mnt/winro/Windows/System32/config/SYSTEM.LOG1 /mnt/winro/Windows/System32/config/SYSTEM.LOG2 2>&1
"' 2>&1 | tee -a "$OUT"

say "== stage 2: stage copies in /data/local/tmp =="
MSYS_NO_PATHCONV=1 adb shell 'su -c "
  rm -f /data/local/tmp/SYSTEM.cur /data/local/tmp/SYSTEM.cur.LOG1 /data/local/tmp/SYSTEM.cur.LOG2
  cp -f /mnt/winro/Windows/System32/config/SYSTEM /data/local/tmp/SYSTEM.cur
  cp -f /mnt/winro/Windows/System32/config/SYSTEM.LOG1 /data/local/tmp/SYSTEM.cur.LOG1 2>/dev/null
  cp -f /mnt/winro/Windows/System32/config/SYSTEM.LOG2 /data/local/tmp/SYSTEM.cur.LOG2 2>/dev/null
  chmod 644 /data/local/tmp/SYSTEM.cur*
  ls -l /data/local/tmp/SYSTEM.cur*
  sha1sum /data/local/tmp/SYSTEM.cur
"' 2>&1 | tee -a "$OUT"

say "== stage 3: pull =="
DN="$(cd "$D" && pwd -W)"   # native C:/... path, adb.exe cannot read /c/... paths
for f in SYSTEM.cur SYSTEM.cur.LOG1 SYSTEM.cur.LOG2; do
  MSYS_NO_PATHCONV=1 adb pull "/data/local/tmp/$f" "$DN/$f" >> "$OUT" 2>&1
done

say "== stage 4: local sha1 =="
sha1sum "$D"/SYSTEM.cur* 2>&1 | tee -a "$OUT"
ls -l "$D"/SYSTEM.cur* | tee -a "$OUT"
