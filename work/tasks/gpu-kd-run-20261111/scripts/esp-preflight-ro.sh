#!/usr/bin/env bash
# esp-preflight-ro.sh - READ-ONLY: state of tablet (Android) and ESP hash vs local images.
# No writes, no mount, no reboot.
set -u
ADB="C:/Users/localuser/AppData/Local/Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools/adb.exe"
S='C:/Users/localuser/AppData/Local/hermes/cache/scratch'
A() { "$ADB" -s ELISH_SERIAL shell "$1" 2>&1 | tr -d '\r'; }

echo "state: $("$ADB" -s ELISH_SERIAL get-state 2>&1 | tr -d '\r')"
echo "product: $(A 'getprop ro.product.device')  slot: $(A 'getprop ro.boot.slot_suffix')"
echo "battery: $(A 'dumpsys battery' | grep -E 'level|status|AC powered|USB powered' | tr '\n' ' ')"
echo "uptime: $(A 'uptime')"
echo "su id: $(A "su -c 'id -u'")"
echo "--- leftovers in /data/local/tmp"
A "su -c 'ls -la /data/local/tmp'" | grep -a -i -E 'esp|bcd' || echo "(none)"
echo "--- esp mounted?"
A "su -c 'grep -i esp /proc/mounts'" || true
echo "--- esp partition sha256 (device, read-only)"
A "su -c 'sha256sum /dev/block/by-name/esp'"
echo "--- local images sha256"
sha256sum "$S/esp-live-20261110.img" "$S/esp-fixed-20261110.img" | sed 's#\*.*/# #'
