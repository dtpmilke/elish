#!/usr/bin/env bash
# esp-write.sh <fixed.img> <expected-old-sha256> - USER-APPROVED write of ESP (COMMANDS 3c step 3) with hash gates.
# Rollback = same script with the live image and the fixed hash as expected-old.
set -u
# device-side paths like /data/local/tmp must not be rewritten by Git Bash (2026-11-11: push landed nowhere)
export MSYS_NO_PATHCONV=1
ADB="C:/Users/localuser/AppData/Local/Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools/adb.exe"
IMG="$1"; OLD="$2"
NEW=$(sha256sum "$IMG" | cut -c1-64)
A() { "$ADB" -s ELISH_SERIAL shell "$1" 2>&1 | tr -d '\r'; }
[ "$("$ADB" -s ELISH_SERIAL get-state 2>&1 | tr -d '\r')" = device ] || { echo "STOP: not in Android"; exit 1; }
CUR=$(A "su -c 'sha256sum /dev/block/by-name/esp'" | cut -c1-64)
echo "device now=$CUR"; echo "expected  =$OLD"; echo "target    =$NEW"
[ "$CUR" = "$OLD" ] || { echo "STOP: device ESP changed since snapshot"; exit 1; }
A "su -c 'grep -q by-name/esp /proc/mounts; grep -c sda35 /proc/mounts'" | head -2
"$ADB" -s ELISH_SERIAL push "$IMG" /data/local/tmp/esp-new.img 2>&1 | tr -d '\r' | tail -1
TMP=$(A "su -c 'sha256sum /data/local/tmp/esp-new.img'" | cut -c1-64)
[ "$TMP" = "$NEW" ] || { echo "STOP: pushed copy hash mismatch ($TMP)"; A "su -c 'rm -f /data/local/tmp/esp-new.img'"; exit 1; }
echo "pushed copy OK"
A "su -c 'dd if=/data/local/tmp/esp-new.img of=/dev/block/by-name/esp bs=1M conv=fsync && sync && echo DD_OK'" | tail -2
AFT=$(A "su -c 'sha256sum /dev/block/by-name/esp'" | cut -c1-64)
A "su -c 'rm -f /data/local/tmp/esp-new.img'"
echo "device after=$AFT"
[ "$AFT" = "$NEW" ] && echo "ESP_WRITE_VERIFIED" || echo "ESP_WRITE_MISMATCH"
