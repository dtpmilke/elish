#!/usr/bin/env bash
# boot-pep12c-mem0.sh - как boot-pep12c.sh, образ e3a1ea06 + mem0 (3b33fb4a, сборка 2026-11-15). fastboot boot only, no flash, no slot change.
set -u
ADB="C:/Users/localuser/AppData/Local/Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools/adb.exe"
FB="C:/Users/localuser/AppData/Local/Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools/fastboot.exe"
IMG='C:/elish-pc/work/dev/mem0-pep12c/out/Mu-elish-dcvs1-pep12c-soid3-mem0.img'

H=$(sha1sum "$IMG" | cut -c1-8)
echo "uefi sha1 prefix: $H"
[ "$H" = "3b33fb4a" ] || { echo "STOP: uefi hash mismatch"; exit 1; }

ST=$("$ADB" -s ELISH_SERIAL get-state 2>&1 | tr -d '\r')
echo "adb state: $ST"
[ "$ST" = "device" ] || { echo "STOP: tablet not in Android"; exit 1; }

"$ADB" -s ELISH_SERIAL reboot bootloader
sleep 10
OK=0
for i in $(seq 1 15); do
  "$FB" devices 2>/dev/null | tr -d '\r' | grep -a -q '^ELISH_SERIAL' && { OK=1; break; }
  sleep 4
done
[ "$OK" = 1 ] || { echo "STOP: no fastboot device ELISH_SERIAL"; exit 1; }
echo "fastboot: $("$FB" devices 2>/dev/null | tr -d '\r')"
"$FB" -s ELISH_SERIAL boot "$IMG" 2>&1 | tr -d '\r' | tail -3
echo "BOOT_SENT $(date +%H:%M:%S)"
