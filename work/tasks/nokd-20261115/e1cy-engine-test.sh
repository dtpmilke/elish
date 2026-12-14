#!/usr/bin/env bash
# e1cy-engine-test.sh - офлайн-проверка тел точек bu12/bu13 пресета preset-e1cy.kd в настоящем движке отладчика (cdb из пакета WinDbg)
# на тестовом процессе x64 (cmd.exe /c exit). Планшет и живая обёртка kd не затрагиваются.
# Подстановки делает e1cy-engine-test.py: @x1 -> псевдорегистр с поддельной структурой DXGKARG в выделенной памяти, @x21 -> поддельный объект.
# Не покрывает: имена регистров ARM64, расширение !pte (есть только в ядре), чтение fffff780`00000008 (в тесте адрес недоступен - это ожидаемо).
# Ожидаемый итог: строка RESULT ok и счётчики t12=9 t14=1 t15=5 t16=7 после [T4].
set -u
HERE="$(cd "$(dirname "$0")" && pwd -W)"
W=$(mktemp -d); WW=$(cygpath -m "$W")
CDB=$(powershell -NoProfile -Command "(Get-AppxPackage Microsoft.WinDbg).InstallLocation" | tr -d '\r')/amd64/cdb.exe
[ -f "$CDB" ] || { echo "STOP: cdb.exe не найден ($CDB)"; exit 1; }
python "$HERE/e1cy-engine-test.py" "$WW/cmds.txt" || exit 1
timeout 120 "$CDB" -y "C:\nosym" "C:\Windows\System32\cmd.exe" /c exit < "$W/cmds.txt" > "$W/out.txt" 2>&1
echo "cdb exit=$?; вывод: $WW/out.txt"
ok=1
chk() { c=$(grep -c -- "$1" "$W/out.txt"); [ "$c" = "$2" ] || { ok=0; echo "НЕ СОШЛОСЬ: '$1' встречено $c, ожидалось $2"; }; }
chk '^\(0:000> \)*\[UPT\]$' 3
chk '\[UPT9\]$' 5
chk '\[T4-after\]' 1
chk '\[T5-after\]' 1
chk '\[SMMU-FLT-STOP\]' 1
chk '\[T6-after\]' 1
chk '\[DONE\]' 1
chk '^13 d ' 2
chk '^\(0:000> \)*12 d ' 1
grep -A4 'T4-after' "$W/out.txt" | grep -E '^\$t1[2456]=|\$t12=' | tr '\n' ' '; echo
[ $ok = 1 ] && echo "RESULT ok" || echo "RESULT FAIL"
