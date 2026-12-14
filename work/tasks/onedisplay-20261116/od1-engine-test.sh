#!/usr/bin/env bash
# od1-engine-test.sh - офлайн-проверка тел точек bu14..bu19 preset-od1.kd в настоящем cdb (пакет WinDbg) на тестовом процессе x64. Планшет и kd не трогает.
# Ожидание: [DISP-FILTER]/[DISP-RD2]/[DISP-RD1] по 4 раза (5 вызовов, лимит 4) + 1 [DISP-FILTER] в BADPTR; [STP] 2 раза (счётчик с 14, лимит 16), [DPM] и [INIT] по 2 раза
# (с 8, лимит 10); все маркеры -after на месте; в bl точки 14..19 выключены (bd), есть одноразовая точка с [STP-RET]/[DPM-RET]/[INIT-RET]. Итог: RESULT ok.
set -u
HERE="$(cd "$(dirname "$0")" && pwd -W)"
W=$(mktemp -d); WW=$(cygpath -m "$W")
CDB=$(powershell -NoProfile -Command "(Get-AppxPackage Microsoft.WinDbg).InstallLocation" | tr -d '\r')/amd64/cdb.exe
[ -f "$CDB" ] || { echo "STOP: cdb.exe не найден ($CDB)"; exit 1; }
python "$HERE/od1-engine-test.py" "$WW/cmds.txt" || exit 1
timeout 120 "$CDB" -y "C:\nosym" "C:\Windows\System32\cmd.exe" /c exit < "$W/cmds.txt" > "$W/out.txt" 2>&1
echo "cdb exit=$?; вывод: $WW/out.txt"
cp -f "$W/out.txt" "$HERE/od1-engine-test.out.txt"
ok=1
chk() { c=$(grep -c -- "$1" "$W/out.txt"); [ "$c" = "$2" ] || { ok=0; echo "НЕ СОШЛОСЬ: '$1' встречено $c, ожидалось $2"; }; }
chk '^\(0:000> \)*\[DISP-FILTER\]$' 5
chk '^\(0:000> \)*\[DISP-RD2\]$' 4
chk '^\(0:000> \)*\[DISP-RD1\]$' 4
chk '^\(0:000> \)*\[STP\]$' 2
chk '^\(0:000> \)*\[DPM\]$' 2
chk '^\(0:000> \)*\[INIT\]$' 2
for n in 14 15 16; do for i in 0 1 2 3 4; do chk "\[bu$n-after-$i\]" 1; done; done
for n in 17 18 19; do for i in 0 1 2; do chk "\[bu$n-after-$i\]" 1; done; done
chk '\[BADPTR-after\]' 1
chk '\[DONE\]' 1
for n in 14 15 16 17 18 19; do chk "^\(0:000> \)*$n d " 1; done
chk 'Syntax error' 0
chk '^\(0:000> \)*  *0 e .*/1 .*ntdll!NtOpenFile' 1
chk 'INIT-RET' 1
[ $ok = 1 ] && echo "RESULT ok" || echo "RESULT FAIL"
