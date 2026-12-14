#!/usr/bin/env bash
# break-watch-test.sh — локальные фикстуры break-watch.sh (BW_DRY=1: Continue не шлётся; kd, планшет и work/runs не трогаются, всё во временном каталоге).
# ЧЕРНОВИК 2026-11-16. Запуск: bash work/tasks/autostart-20261116/break-watch-test.sh   (~25 с). Ожидание: итоговая строка 'RESULT: все N фикстур PASS'.
set -u
T=C:/elish-pc/work/tasks/autostart-20261116
W=$(mktemp -d)
NL=$'\n'
STRAY1="Break instruction exception - code 80000003 (first chance)${NL}qci2c8250+0x3f68:${NL}fffff803\`43813f68 2a0003f4 mov         w20,w0${NL}>>> g"
STRAY2="Break instruction exception - code 80000003 (first chance)${NL}Wdf01000!FxPoxInterface::InitializeComponents+0xc4:${NL}fffff803\`43813f68 2a0003f4 mov         w20,w0"
OWN="Break instruction exception - code 80000003 (first chance)${NL}qcdxkm8250+0x9bf4:${NL}fffff802\`1f959bf4 d43e0000 brk         #0xF000"
BANNER="Break instruction exception - code 80000003 (first chance)${NL}*******************************************************************************${NL}*                                                                             *"
BPHIT="Breakpoint 13 hit${NL}qcdxkm8250+0x1335f0:${NL}fffff802\`1f9335f0 d503237f pacibsp"
STALE="prelude line${NL}${STRAY1}${NL}kd> more old output"
NAMES="A B C D E F G H J"
mk()  { mkdir -p "$W/$1"; echo KD_PRESET_TO_GO_SECONDS=1 > "$W/$1/cycle.log"; echo '{ "State":  "running" }' > "$W/$1/status.json"; printf '%s\n' "$2" > "$W/$1/out.log"; }
run() { ( cd "$W/$1"; BW_DRY=1 KD_OUT="$W/$1/out.log" KD_STATUS="$W/$1/status.json" BW_CYCLE_LOG="$W/$1/cycle.log" BW_RUNS="$W/$1" bash $T/break-watch.sh "$1" 19 > "$W/$1/bw.out" 2>&1 & ) ; }
app() { printf '%s\n' "$2" >> "$W/$1/out.log"; echo '{ "State":  "break" }' > "$W/$1/status.json"; }   # новая остановка: строки в лог, затем State=break
resume() { echo '{ "State":  "running" }' > "$W/$1/status.json"; }                                                  # kd получил g
mk A "boot noise";   mk B "boot noise";   mk C "boot noise";   mk D "boot noise"
mk E "$STALE";       mk F "$STALE";       mk G "boot noise";   mk H "boot noise";   mk J "$STALE"
for n in $NAMES; do run $n; done
sleep 1; ( cd "$W/H"; BW_DRY=1 KD_OUT="$W/H/out.log" KD_STATUS="$W/H/status.json" BW_CYCLE_LOG="$W/H/cycle.log" BW_RUNS="$W/H" bash $T/break-watch.sh H 5 > "$W/H/bw2.out" 2>&1 )   # второй запуск под тем же тегом
sleep 2
app A "$STRAY1"; app B "$STRAY2"; app C "$OWN"; app D "$BANNER"; app E "$BPHIT"; app F "$OWN"; app G "$STRAY1"; app J "$STRAY2"
sleep 5
resume A; resume B; resume J; resume G
sleep 3
app G "$OWN"     # G: после Continue новая остановка другого типа
sleep 11
cont() { grep -a -c 'известная случайная остановка' "$W/$1/bw.out"; }
nocont() { grep -a -c 'НЕ продолжаю' "$W/$1/bw.out"; }
P=0; F=0
chk() { # chk <имя> <ожид.Continue> <ожид.НЕ продолжаю> <описание>
  c=$(cont $1); k=$(nocont $1)
  if [ "$c" = "$2" ] && [ "$k" = "$3" ]; then echo "PASS $1 ($4): continue=$c no-continue=$k"; P=$((P+1)); else echo "FAIL $1 ($4): continue=$c (ожид. $2) no-continue=$k (ожид. $3)"; F=$((F+1)); fi; }
chk A 1 0 "qci2c8250+0x3f68 -> Continue"
chk B 1 0 "Wdf01000 InitializeComponents -> Continue"
chk C 0 1 "brk самого qcdx -> не продолжать"
chk D 0 1 "баннер **** -> не продолжать"
chk E 0 1 "п.8: устаревшая известная остановка до офсета + НОВАЯ остановка другого типа (bp-hit, без «Break instruction exception») -> не продолжать"
chk F 0 1 "п.8: устаревшая известная до офсета + новый brk qcdx -> не продолжать"
chk G 1 1 "известная -> Continue, затем остановка другого типа -> не продолжать"
chk J 1 0 "п.8: устаревшая до офсета + новая известная -> ровно ОДИН Continue"
if grep -a -q 'уже запускался' "$W/H/bw2.out"; then echo "PASS H (повторный запуск под тем же тегом отказывается)"; P=$((P+1)); else echo "FAIL H: повтор не отклонён"; F=$((F+1)); fi
if [ -d "$W/A/A-bw.lock" ] || [ -d "$W/B/B-bw.lock" ]; then echo "FAIL: замок не снят по выходу"; F=$((F+1)); else echo "PASS замки сняты по выходу"; P=$((P+1)); fi
rm -rf "$W"
[ "$F" -eq 0 ] && echo "RESULT: все $P фикстур PASS" || echo "RESULT: $F FAIL из $((P+F))"
