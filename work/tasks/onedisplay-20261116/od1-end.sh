#!/usr/bin/env bash
# od1-end.sh - конец прогона OD1: если цель ещё бежит, делает break; затем шлёт строки od1-end.kdc по одной (кольца ошибок, стек, блокировки).
# Цель НЕ продолжает и НЕ перезагружает (.reboot шлёт координатор отдельно). Вывод: work/runs/od1-end.log, копии колец в work/runs/.
set -u
R=C:/elish-pc; HERE="$(cd "$(dirname "$0")" && pwd -W)"
KD="bash $R/tools/kd-v3/kd-cmd.sh"
st=$($KD status 2>/dev/null | sed -n 2p)
echo "$(date +%T) $st"
if echo "$st" | grep -q 'state=running'; then
  $KD break; echo "break rc=$?"
  st=$($KD status 2>/dev/null | sed -n 2p); echo "$(date +%T) $st"
fi
echo "$st" | grep -q -E 'state=(break|target_fatal)' || { echo "STOP: цель не остановлена - съём не выполняется"; exit 1; }
SZ=$(stat -c %s /c/kd/out.log 2>/dev/null || echo 0)
T=$(mktemp); TW=$(cygpath -m "$T")
n=0; bad=0
while IFS= read -r line || [ -n "$line" ]; do
  line="${line%$'\r'}"
  case "$line" in ''|'#'*) continue;; esac
  printf '%s\n' "$line" > "$T"
  KD_ALLOW_DANGER=1 $KD file "$TW" 300 > /dev/null 2>&1; rc=$?
  n=$((n+1)); [ $rc -eq 0 ] || { bad=$((bad+1)); echo "rc=$rc :: $line"; }
done < "$HERE/od1-end.kdc"
rm -f "$T"
tail -c +$((SZ+1)) /c/kd/out.log > "$R/work/runs/od1-end.log"
cp -f /c/kd/log/od1-ring-*.bin "$R/work/runs/" 2>/dev/null
echo "$(date +%T) команд=$n, с ошибкой=$bad; лог: work/runs/od1-end.log"
ls -la "$R"/work/runs/od1-ring-*.bin 2>/dev/null
$KD status 2>/dev/null | sed -n 2p
