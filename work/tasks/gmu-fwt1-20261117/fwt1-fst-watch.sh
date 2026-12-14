#!/usr/bin/env bash
# fwt1-fst-watch.sh [max_sec] — операторский автоотпуск ИЗВЕСТНОЙ ложной остановки qcdx+0x78d0 (FST brk, AS5/AS6).
# Только эта локация; остальные остановки (ловушка HFI-TMO-STOP, gate, чужие brk) НЕ трогает.
# Логика break-watch.sh: офсет out.log на старте, только свежие строки, после Continue офсет обновляется.
# Замок work/runs/fwt1-fstwatch.lock, лог work/runs/fwt1-fstwatch.log. BW_DRY=1 — не слать Continue (тест).
set -u
MAX="${1:-1200}"; R=C:/elish-pc
RUNS="${BW_RUNS:-$R/work/runs}"
OUT="${KD_OUT:-/c/kd/out.log}"; STATUS="${KD_STATUS:-/c/kd/status.json}"
LOCK="$RUNS/fwt1-fstwatch.lock"; LOG="$RUNS/fwt1-fstwatch.log"
mkdir "$LOCK" 2>/dev/null || { echo "FSTWATCH: замок $LOCK уже есть - выход"; exit 0; }
trap 'rmdir "$LOCK" 2>/dev/null' EXIT
trap 'exit 0' TERM INT
lines() { local n; n=$(wc -l < "$OUT" 2>/dev/null | tr -d ' '); echo "${n:-0}"; }
START=$(lines); T0=$SECONDS; N=0; WARNED=""; HOLD=0
echo "FSTWATCH: старт, офсет out.log = $START строк, лимит $MAX с" | tee "$LOG"
while [ $((SECONDS - T0)) -lt "$MAX" ]; do
  CUR=$(lines); [ "$CUR" -lt "$START" ] && START=0
  S=$(grep -a -o '"State": *"[a-z_]*"' "$STATUS" 2>/dev/null | head -1 | sed 's/.*"\([a-z_]*\)"$/\1/')
  if [ "$S" = break ] && [ "$SECONDS" -ge "$HOLD" ]; then
    BL=$(awk -v s="$START" 'NR>s && /Break instruction exception/ {n=NR} END{if(n) print n}' "$OUT")
    if [ -n "$BL" ]; then
      LOC=$(sed -n "$((BL+1))p" "$OUT" | tr -d '\r')
      case "$LOC" in
        qcdxkm8250+0x78d0:*)
          N=$((N+1)); echo "FSTWATCH: $(date +%T) известная ложная #$N ($LOC) -> Continue" | tee -a "$LOG"
          [ "${BW_DRY:-}" = 1 ] || powershell -NoProfile -ExecutionPolicy Bypass -File $R/tools/kd-v3/kd-send.ps1 -Continue -Force -KdDir C:/kd -ClearBlock </dev/null >>"$LOG" 2>&1
          START=$(lines); HOLD=$((SECONDS + 6)); WARNED="" ;;
        "") : ;;
        *) [ "$WARNED" = "$START:$BL" ] || { echo "FSTWATCH: $(date +%T) остановка НЕ FST - не трогаю: [$LOC]" | tee -a "$LOG"; WARNED="$START:$BL"; } ;;
      esac
    fi
  fi
  sleep 3
done
echo "FSTWATCH: конец, отпущено $N" | tee -a "$LOG"
