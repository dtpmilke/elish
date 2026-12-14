#!/usr/bin/env bash
# e1cz-engine-test.sh - офлайн-проверка тела bu13 пресета preset-e1cz.kd в настоящем cdb (WinDbg) на тестовом процессе x64 (cmd.exe /c exit).
# Планшет и живая обёртка kd не затрагиваются. Не покрывает регистры ARM64 и чтение KUSER ядра (в тесте подставлен 7ffe0008).
# Ожидаемо: RESULT ok. T1 - точная строка [U]; T2/T4 - без строк; T3 - обрезанная строка до адреса таблицы + Memory access error;
# T4-counters t12=4 t14=1 t16=2; T5 - bd 13 по лимиту; T6 - НАСТОЯЩАЯ точка на ntdll!NtClose с телом как в пресете (экранирование \"),
# старт с $t12 = 0n19990: ровно 10 строк [U], затем точка выключается сама.
set -u
HERE="$(cd "$(dirname "$0")" && pwd -W)"
W=$(mktemp -d); WW=$(cygpath -m "$W")
CDB=$(powershell -NoProfile -Command "(Get-AppxPackage Microsoft.WinDbg).InstallLocation" | tr -d '\r')/amd64/cdb.exe
[ -f "$CDB" ] || { echo "STOP: cdb.exe не найден ($CDB)"; exit 1; }
python "$HERE/e1cz-engine-test.py" "$WW/cmds.txt" || exit 1
timeout 120 "$CDB" -y "C:\nosym" "C:\Windows\System32\cmd.exe" /c exit < "$W/cmds.txt" > "$W/out.txt" 2>&1
echo "cdb exit=$?; вывод: $WW/out.txt"
O="$W/out.txt"; ok=1
fail() { ok=0; echo "НЕ СОШЛОСЬ: $1"; }
RX='\[U\] 2404976000 0 176 1 0 [0-9a-f]+ ffff808800314000 11 1dd2cd$'
sec() { sed -n "/\\[$1\\] /,/\\[$1-after\\]/p" "$O"; }
[ "$(sec T1 | grep -E -c "$RX")" = 1 ] || fail "T1 строка [U]"
sec T3 | grep -E -q '\[U\] 2404976000 0 176 1 0 [0-9a-f]+ ffff808800314000 Memory access error' || fail "T3 обрезанная строка"
for m in T1 T2 T3 T4 T5; do grep -q "\[$m-after\]" "$O" || fail "$m маркер"; done
for m in T2 T4; do [ "$(sec $m | grep -E -c '(^|> )\[U\] [0-9a-f]')" = 0 ] || fail "$m без [U]"; done
sed -n '/\[T4-counters\]/,/\[T5\]/p' "$O" | tr '\n' ' ' | grep -q '\$t12=0*4 .*\$t14=0*1 .*\$t16=0*2 ' || fail "T4 счётчики"
sed -n '/\[T5-after\]/,/\[T6\]/p' "$O" | grep -E -q '^(0:000> )*13 d ' || fail "T5 bd 13"
n6=$(sed -n '/\[T6\] real/,$p' "$O" | grep -E -c "$RX")
echo "T6: строк [U]=$n6 (ожидалось 10)"
[ "$n6" = 10 ] || fail "T6 настоящая точка"
grep -E -i 'syntax error|Couldn.t resolve|Unknown command' "$O" | head -5
[ $ok = 1 ] && echo "RESULT ok" || echo "RESULT FAIL"
