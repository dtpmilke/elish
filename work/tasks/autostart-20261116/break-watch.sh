#!/usr/bin/env bash
# break-watch.sh <tag> [max_sec] — ЧЕРНОВИК 2026-11-16, НЕ ПРОВЕРЕНО НА УСТРОЙСТВЕ (логика проверена локально: break-watch-test.sh). tag уникален.
# Запускается в фоне ДО debug-cycle (autostart-cycle.sh это делает сам и убирает по выходу). Ждёт строку KD_PRESET_TO_GO_SECONDS в work/runs/<tag>-cycle.log (g отправлен),
# затем каждые 2 с смотрит status.json.
# ОФСЕТ: на момент отправки g запоминается число строк out.log (START); учитываются ТОЛЬКО строки номером > START. После каждого Continue START := текущее число строк.
#   Старые остановки в логе (в том числе «известные») не считаются; State=break без свежей строки «Break instruction exception» - остановка другого типа (bp-hit, gate) - НЕ продолжается.
# Классификация ТОЛЬКО по строке-местоположению сразу после свежей «Break instruction exception» (маркеры qcdxkm8250+0x… в хвосте лога печатаются постоянно и в счёт не идут):
#   qci2c8250+0x3f68: / Wdf01000!FxPoxInterface::InitializeComponents+0xc4:  -> известная случайная остановка -> kd-send -Continue (долгая остановка на живом GPU = HFI-таймауты/TDR)
#   qcdxkm8250+0x…: (brk самого qcdx), баннер «****», что угодно иное  -> НЕ продолжать: решает координатор
# Повторный запуск под тем же тегом отказывается работать (замок work/runs/<tag>-bw.lock, снимается по выходу).
# Переменные для локальной проверки: KD_OUT, KD_STATUS, BW_CYCLE_LOG, BW_RUNS, BW_DRY=1 (не слать Continue). Не использовать с preset-auto-gate.kd.
set -u
TAG="${1:?tag}"; MAX="${2:-900}"; R=C:/elish-pc
RUNS="${BW_RUNS:-$R/work/runs}"; LOG="${BW_CYCLE_LOG:-$RUNS/$TAG-cycle.log}"
OUT="${KD_OUT:-/c/kd/out.log}"; STATUS="${KD_STATUS:-/c/kd/status.json}"
LOCK="$RUNS/$TAG-bw.lock"
mkdir "$LOCK" 2>/dev/null || { echo "BW: под тегом $TAG уже запускался (замок $LOCK) - выход"; exit 0; }
trap 'rmdir "$LOCK" 2>/dev/null' EXIT
trap 'exit 0' TERM INT
for i in $(seq 1 600); do grep -a -q 'KD_PRESET_TO_GO_SECONDS' "$LOG" 2>/dev/null && break; sleep 2; done
grep -a -q 'KD_PRESET_TO_GO_SECONDS' "$LOG" 2>/dev/null || { echo "BW: g не отправлялся, выход"; exit 0; }
lines() { local n; n=$(wc -l < "$OUT" 2>/dev/null | tr -d ' '); echo "${n:-0}"; }
START=$(lines); T0=$SECONDS; N=0; WARNED=""; HOLD=0
echo "BW: старт наблюдения, офсет out.log = $START строк"
while [ $((SECONDS - T0)) -lt "$MAX" ]; do
  CUR=$(lines); [ "$CUR" -lt "$START" ] && START=0     # ротация/усечение лога
  S=$(grep -a -o '"State": *"[a-z_]*"' "$STATUS" 2>/dev/null | head -1 | sed 's/.*"\([a-z_]*\)"$/\1/')
  if [ "$S" = break ] && [ "$SECONDS" -ge "$HOLD" ]; then
    BL=$(awk -v s="$START" 'NR>s && /Break instruction exception/ {n=NR} END{if(n) print n}' "$OUT")
    if [ -z "$BL" ]; then
      [ "$WARNED" = "nb:$START" ] || { echo "BW: $(date +%T) State=break без свежей «Break instruction exception» (остановка другого типа) - НЕ продолжаю"; WARNED="nb:$START"; }
    else
      LOC=$(sed -n "$((BL+1))p" "$OUT" | tr -d '\r')
      case "$LOC" in
        qci2c8250+0x3f68:*|Wdf01000!FxPoxInterface::InitializeComponents+0xc4:*)
          N=$((N+1)); echo "BW: $(date +%T) известная случайная остановка #$N ($LOC) -> Continue"
          [ "${BW_DRY:-}" = 1 ] || powershell -NoProfile -ExecutionPolicy Bypass -File $R/tools/kd-v3/kd-send.ps1 -Continue -Force -KdDir C:/kd -ClearBlock </dev/null 2>&1 | tail -2
          START=$(lines); HOLD=$((SECONDS + 6)); WARNED="" ;;
        "") : ;;   # строка-местоположение ещё не дописана: подождать
        *) [ "$WARNED" = "$START:$BL" ] || { echo "BW: $(date +%T) остановка НЕ из списка известных - НЕ продолжаю: [$LOC]"; WARNED="$START:$BL"; } ;;
      esac
    fi
  fi
  sleep 2
done
echo "BW: конец наблюдения, известных случайных остановок снято: $N"
