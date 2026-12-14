#!/usr/bin/env bash
# esp-stage.sh - read-only ESP snapshot from the tablet + local BCD patch on a copy + diff report. No device writes.
set -u
ADB="C:/Users/localuser/AppData/Local/Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools/adb.exe"
D='C:/Users/localuser/AppData/Local/Temp/claude/61877f75a4604995/c7a00d30-02c1-4a1e-9556-c895b52dc76d/scratchpad'
DW='/mnt/c/Users/localuser/AppData/Local/Temp/claude/61877f75a4604995/c7a00d30-02c1-4a1e-9556-c895b52dc76d/scratchpad'
TS=$(date +%H%M)
LIVE="esp-live-1111-$TS.img"; FIX="esp-fixed-1111-$TS.img"
[ "$("$ADB" -s ELISH_SERIAL get-state 2>&1 | tr -d '\r')" = device ] || { echo "STOP: not in Android"; exit 1; }
DEV1=$("$ADB" -s ELISH_SERIAL shell "su -c 'sha256sum /dev/block/by-name/esp'" | tr -d '\r' | cut -c1-64)
"$ADB" -s ELISH_SERIAL exec-out "su -c 'cat /dev/block/by-name/esp'" > "$D/$LIVE"
DEV2=$("$ADB" -s ELISH_SERIAL shell "su -c 'sha256sum /dev/block/by-name/esp'" | tr -d '\r' | cut -c1-64)
LOC=$(sha256sum "$D/$LIVE" | cut -c1-64)
echo "device before=$DEV1"; echo "device after =$DEV2"; echo "local live   =$LOC  size=$(stat -c %s "$D/$LIVE")"
[ "$DEV1" = "$DEV2" ] && [ "$DEV1" = "$LOC" ] || { echo "STOP: snapshot mismatch"; exit 1; }
MSYS_NO_PATHCONV=1 wsl -d Ubuntu-24.04 -- bash "$DW/esp-fix-local.sh" "$DW/$LIVE" "$DW/$FIX" 2>&1 | tr -d '\000'
python -I - "$D/$LIVE" "$D/$FIX" <<'E'
import sys
a=open(sys.argv[1],'rb'); b=open(sys.argv[2],'rb'); off=0; runs=[]
while True:
    x=a.read(1<<20); y=b.read(1<<20)
    if not x and not y: break
    if x!=y:
        for i in range(0,max(len(x),len(y)),4096):
            if x[i:i+4096]!=y[i:i+4096]:
                o=off+i
                if runs and o-runs[-1][1]<=4096: runs[-1][1]=o+4096
                else: runs.append([o,o+4096])
    off+=len(x)
print('DIFF runs:',[(hex(s),hex(e)) for s,e in runs],'total KiB',sum(e-s for s,e in runs)//1024)
E
echo "LIVE=$LIVE"; echo "FIX=$FIX"
