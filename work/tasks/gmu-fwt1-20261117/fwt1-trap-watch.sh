#!/usr/bin/env bash
# fwt1-trap-watch.sh — ждёт [HFI-TMO-STOP] в /c/kd/out.log, шлёт fwt1-hfi-capture.kdc, снимает ТОЛЬКО ловушку ba (w4 [H+0x196c]) и шлёт g.
# Урок AS6: цель заморожена ловушкой до SSH — съём слать сразу через kd, затем bc ловушки и g.
# Аргумент: таймаут ожидания в секундах (по умолчанию 600). Лог: work/runs/fwt1-trapwatch.log
set -u
R=C:/elish-pc; T=$R/work/tasks/gmu-fwt1-20261117
KD="bash $R/tools/kd-v3/kd-cmd.sh"
LIMIT="${1:-600}"
OUT=$R/work/runs/fwt1-trapwatch.log
: > "$OUT"
say() { echo "$*" | tee -a "$OUT"; }
send() { # send <строка kd> <таймаут>
  local line="$1" to="${2:-60}"
  local f; f=$(mktemp); printf '%s\n' "$line" > "$f"
  KD_ALLOW_DANGER=1 $KD file "$(cygpath -m "$f")" "$to" >> "$OUT" 2>&1
  local rc=$?; rm -f "$f"; return $rc
}
say "$(date +%T) жду [HFI-TMO-STOP] до $LIMIT с"
n=0
while [ $n -lt "$LIMIT" ]; do
  grep -a -q '^\[HFI-TMO-STOP\]' /c/kd/out.log && break
  sleep 5; n=$((n+5))
done
grep -a -q '^\[HFI-TMO-STOP\]' /c/kd/out.log || { say "STOP: ловушка не сработала за $LIMIT с"; exit 1; }
say "$(date +%T) ловушка сработала (+$n с)"
sleep 3
cp -f "$T/fwt1-hfi-capture.kdc" C:/kd/log/fwt1-hfi-capture.kdc
say "$(date +%T) съём -> kd"
KD_ALLOW_DANGER=1 $KD file "C:\\kd\\log\\fwt1-hfi-capture.kdc" 240 >> "$OUT" 2>&1
say "$(date +%T) capture rc=$?"
sleep 2
send "bl" 60
sleep 2
BP=$(tail -60 /c/kd/out.log | tr -d '\r' | grep -a ' w4 ' | grep -a -o '^ *[0-9]\+' | tr -d ' ' | head -1)
say "$(date +%T) ловушка bp='${BP:-не найдена}'"
if [ -n "${BP:-}" ]; then
  send "bc $BP" 60
  say "$(date +%T) bc $BP rc=$?"
fi
sleep 1
send "g" 60
say "$(date +%T) g rc=$?"
sleep 20
$KD status 2>/dev/null | sed -n 2p | tee -a "$OUT"
say "$(date +%T) TRAPWATCH DONE"
