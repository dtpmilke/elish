#!/usr/bin/env bash
# READ-ONLY: stage Windows logs/db from the win volume and pull them to the PC.
set -u
D="$(cd "$(dirname "$0")" && pwd)"; cd "$D" || exit 1
DN="$(pwd -W)"
OUT="$D/logs-pull.log"; : > "$OUT"
say() { echo "$*" | tee -a "$OUT"; }

say "== mount win ro"
MSYS_NO_PATHCONV=1 adb shell 'su -c "
  mkdir -p /mnt/winro
  mount | grep -q "/mnt/winro" || /system_ext/bin/mount.ntfs -o ro /dev/block/sda36 /mnt/winro
  mount | grep winro
  ls -l /mnt/winro/Windows/System32/winevt/Logs/System.evtx /mnt/winro/Windows/System32/config/SYSTEM 2>&1
"' 2>&1 | tee -a "$OUT"

say "== stage"
MSYS_NO_PATHCONV=1 adb shell 'su -c "
  S=/data/local/tmp/wlog; mkdir -p \$S; rm -f \$S/*
  cp -f /mnt/winro/Windows/System32/winevt/Logs/System.evtx \$S/System.evtx
  cp -f \"/mnt/winro/Windows/System32/winevt/Logs/Microsoft-Windows-Kernel-PnP%4Device.evtx\" \$S/KernelPnPDevice.evtx 2>/dev/null
  cp -f \"/mnt/winro/Windows/System32/winevt/Logs/Microsoft-Windows-Kernel-PnP%4Configuration.evtx\" \$S/KernelPnPConfig.evtx 2>/dev/null
  cp -f /mnt/winro/Windows/System32/winevt/Logs/Application.evtx \$S/Application.evtx 2>/dev/null
  cp -f /mnt/winro/Windows/INF/setupapi.dev.log \$S/setupapi.dev.log 2>/dev/null
  cp -f /mnt/winro/Windows/System32/config/SYSTEM \$S/SYSTEM.after2
  chmod 644 \$S/*
  ls -l \$S
  sha256sum \$S/*
"' 2>&1 | tee -a "$OUT"

for f in System.evtx KernelPnPDevice.evtx KernelPnPConfig.evtx Application.evtx setupapi.dev.log SYSTEM.after2; do
  MSYS_NO_PATHCONV=1 adb pull "/data/local/tmp/wlog/$f" "$DN/$f" >> "$OUT" 2>&1
done

say "== local hashes"
sha256sum "$D"/System.evtx "$D"/KernelPnPDevice.evtx "$D"/KernelPnPConfig.evtx "$D"/Application.evtx "$D"/setupapi.dev.log "$D"/SYSTEM.after2 2>&1 | tee -a "$OUT"
