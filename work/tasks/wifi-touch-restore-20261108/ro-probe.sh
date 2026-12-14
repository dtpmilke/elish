#!/usr/bin/env bash
# READ-ONLY probe: where are we (Android/OrangeFox/Windows), is win mounted,
# where is SYSTEM hive. Writes nothing to the tablet.
set -u
OUT="$(dirname "$0")/ro-probe.txt"
: > "$OUT"
log() { echo "=== $* ===" >> "$OUT"; }

log date; date >> "$OUT" 2>/dev/null

log "adb devices"
adb devices -l >> "$OUT" 2>&1

log "id / getprop"
MSYS_NO_PATHCONV=1 adb shell 'id; getprop ro.product.device; getprop ro.build.version.release; getprop ro.boot.slot_suffix' >> "$OUT" 2>&1

log "by-name win/esp"
MSYS_NO_PATHCONV=1 adb shell 'ls -l /dev/block/by-name/ | grep -Ei "win|esp|userdata" ; echo ---; cat /proc/partitions | tail -20' >> "$OUT" 2>&1

log "mounts"
MSYS_NO_PATHCONV=1 adb shell 'mount | grep -Ei "ntfs|sda3[0-9]|win|esp" ; echo ---; ls -d /mnt/* 2>/dev/null' >> "$OUT" 2>&1

log "candidate SYSTEM hive paths"
MSYS_NO_PATHCONV=1 adb shell 'for d in /mnt/win /mnt/winro /mnt/windows /mnt/ntfs /mnt/Win /sdcard/Win; do [ -d "$d" ] && echo "DIR $d" && ls -l "$d/Windows/System32/config/SYSTEM" 2>/dev/null; done; echo DONE' >> "$OUT" 2>&1

log "tools in recovery"
MSYS_NO_PATHCONV=1 adb shell 'command -v mount.ntfs fsck.ntfs ntfs-3g hivexsh nc busybox; echo ---; id' >> "$OUT" 2>&1

echo "wrote $OUT"
cat "$OUT"
