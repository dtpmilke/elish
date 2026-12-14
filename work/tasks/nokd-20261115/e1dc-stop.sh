#!/usr/bin/env bash
# e1dc-stop.sh [tag] (копия e1db-stop.sh/e1cy-stop.sh: команды e1dc-stop.kdc, файлы e1dc-*flt*.bin) - съём на ОСТАНОВЛЕННОЙ цели после [SMMU-FLT-STOP] (точка bu12 пресета E1cy).
# Шлёт строки e1dc-stop.kdc по одной (сбой одной команды не отменяет остальные), цель НЕ продолжает (g не шлёт).
# Только чтение RAM цели и запись файлов на ПК. Вывод: work/runs/<tag>-stop.log; копии файлов колец - в work/runs/.
# Запуск: bash work/tasks/nokd-20261115/e1dc-stop.sh e1dc
set -u
TAG="${1:-e1dc}"; R=C:/elish-pc; HERE="$(cd "$(dirname "$0")" && pwd -W)"
KD="bash $R/tools/kd-v3/kd-cmd.sh"
st=$($KD status 2>/dev/null | sed -n 2p)
echo "$(date +%T) $st"
echo "$st" | grep -q -E 'state=(break|target_fatal)' || { echo "STOP: цель не остановлена - съём не выполняется"; exit 1; }
SZ=$(stat -c %s /c/kd/out.log 2>/dev/null || echo 0)
T=$(mktemp); TW=$(cygpath -m "$T")
n=0; bad=0
while IFS= read -r line || [ -n "$line" ]; do
  line="${line%$'\r'}"
  case "$line" in ''|'#'*) continue;; esac
  printf '%s\n' "$line" > "$T"
  KD_ALLOW_DANGER=1 $KD file "$TW" 180 > /dev/null 2>&1; rc=$?
  n=$((n+1)); [ $rc -eq 0 ] || { bad=$((bad+1)); echo "rc=$rc :: $line"; }
done < "$HERE/e1dc-stop.kdc"
rm -f "$T"
tail -c +$((SZ+1)) /c/kd/out.log > "$R/work/runs/$TAG-stop.log"
cp -f /c/kd/log/e1dc-*flt*.bin "$R/work/runs/" 2>/dev/null
echo "$(date +%T) команд=$n, с ошибкой=$bad; лог: work/runs/$TAG-stop.log"
ls -la "$R"/work/runs/e1dc-*flt*.bin 2>/dev/null
$KD status 2>/dev/null | sed -n 2p
