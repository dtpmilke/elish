#!/usr/bin/env bash
set -u
R=C:/elish-pc; T=$R/work/tasks/gmu-fwt1-20261117
TAG="${1:?tag}"; LIMIT="${2:-900}"
KD="bash $R/tools/kd-v3/kd-cmd.sh"
OUT=$R/work/runs/$TAG-fwt2watch.log
LOG=/c/kd/out.log
: > "$OUT"
say() { echo "$*" | tee -a "$OUT"; }
send() {
  local line="$1" to="${2:-60}" f
  f=$(mktemp); printf '%s\n' "$line" > "$f"
  KD_ALLOW_DANGER=1 $KD file "$(cygpath -m "$f")" "$to" >> "$OUT" 2>&1
  local rc=$?; rm -f "$f"; return $rc
}
START=$(wc -l < "$LOG" 2>/dev/null | tr -d ' '); START=${START:-0}
say "$(date +%T) жду HFI/SMMU до $LIMIT с, offset=$START"
n=0; EVENT=""
while [ $n -lt "$LIMIT" ]; do
  CUR=$(wc -l < "$LOG" 2>/dev/null | tr -d ' '); CUR=${CUR:-0}
  [ "$CUR" -lt "$START" ] && START=0
  if tail -n +$((START+1)) "$LOG" | grep -a -Eq '^([0-9]+: kd> )?\[HFI-TMO-STOP\]'; then EVENT=HFI; break; fi
  if tail -n +$((START+1)) "$LOG" | grep -a -Eq '^([0-9]+: kd> )?\[SMMU-FLT-STOP\]'; then EVENT=SMMU; break; fi
  if tail -n +$((START+1)) "$LOG" | grep -a -q '^Unload module qcdxkm8250.sys'; then say "$(date +%T) qcdx выгружен до ловушки"; exit 2; fi
  sleep 3; n=$((n+3))
done
[ -n "$EVENT" ] || { say "STOP: событий нет за $LIMIT с"; exit 1; }
say "$(date +%T) событие=$EVENT (+$n с)"
sleep 2
if [ "$EVENT" = HFI ]; then SRC=fwt2-hfi-capture.kdc; else SRC=fwt2-smmu-capture.kdc; fi
rm -f C:/kd/log/fwt2-*.bin
cp -f "$T/$SRC" C:/kd/log/fwt2-capture.kdc
KD_ALLOW_DANGER=1 $KD file 'C:\kd\log\fwt2-capture.kdc' 240 >> "$OUT" 2>&1
CRC=$?; say "$(date +%T) capture rc=$CRC"
[ "$CRC" -eq 0 ] || { say "STOP: capture не выполнен, цель не отпускаю"; exit 3; }
sleep 2
send "bl" 60 || { say "STOP: bl не выполнен, цель не отпускаю"; exit 4; }
sleep 2
if [ "$EVENT" = HFI ]; then
  BP=$(tail -100 "$LOG" | tr -d '\r' | awk '/ w4 / { for (i=1; i<=NF; i++) if ($i ~ /^[0-9]+$/ && $(i+1) == "e") { print $i; exit } }' | tail -1)
else
  BP=12
fi
say "$(date +%T) снимаю точку bp='${BP:-не найдена}'"
if [ -n "${BP:-}" ]; then send "bc $BP" 60 || { say "STOP: bc не выполнен, цель не отпускаю"; exit 5; }; fi
sleep 1
powershell -NoProfile -ExecutionPolicy Bypass -File $R/tools/kd-v3/kd-send.ps1 -Continue -Force -KdDir C:/kd -ClearBlock </dev/null >> "$OUT" 2>&1
GRC=$?; say "$(date +%T) g rc=$GRC"
[ "$GRC" -eq 0 ] || [ "$GRC" -eq 3 ] || exit 6
cp -f C:/kd/log/fwt2-*.bin "$R"/work/runs/ 2>/dev/null
for f in "$R"/work/runs/fwt2-*.bin; do [ -e "$f" ] && mv -f "$f" "$R/work/runs/$TAG-$(basename "$f")"; done
say "$(date +%T) FWT2WATCH DONE event=$EVENT"
