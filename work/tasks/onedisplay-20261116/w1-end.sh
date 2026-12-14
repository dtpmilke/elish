#!/usr/bin/env bash
# w1-end.sh - конец прогона W1 (= od3-end.sh + приёмочные dd p1w): break (если цель бежит), H = x0 первой [SLEEP-OBS] после arm (work/runs/w1-offset.txt), затем съём по строке:
# кольца ошибок L0/L1/L2, командное кольцо GPU poi(H+0x12d8) 64К, поля H, KUSER, k, !locks. БЕЗ !stacks (в OD1 его таймаут заблокировал .reboot).
# Цель НЕ продолжает и НЕ перезагружает (.reboot - координатор отдельно). Вывод: work/runs/w1-end.log, файлы в work/runs/.
set -u
R=C:/elish-pc
KD="bash $R/tools/kd-v3/kd-cmd.sh"
st=$($KD status 2>/dev/null | sed -n 2p)
echo "$(date +%T) $st"
if echo "$st" | grep -q 'state=running'; then
  $KD break; echo "break rc=$?"
  st=$($KD status 2>/dev/null | sed -n 2p); echo "$(date +%T) $st"
fi
echo "$st" | grep -q -E 'state=(break|target_fatal)' || { echo "STOP: цель не остановлена - съём не выполняется"; exit 1; }
OFF=$(cat $R/work/runs/w1-offset.txt 2>/dev/null || echo 0)
H=$(tail -c +$((OFF+1)) /c/kd/out.log | tr -d '\r' | grep -a -A1 '^\[SLEEP-OBS\]$' | sed -n 's/^x0=\([0-9a-f]\{16\}\)$/\1/p' | head -1)
echo "H=$H"
CMDS=$(mktemp)
{
  echo '.echo [W1-END]'
  echo '.writemem C:/kd/log/w1-ring-end-l0.bin poi(qcdxkm8250+0x1c6b80) L?0x2800'
  echo '.writemem C:/kd/log/w1-ring-end-l1.bin poi(qcdxkm8250+0x1c6c18) L?0x780'
  echo '.writemem C:/kd/log/w1-ring-end-l2.bin poi(qcdxkm8250+0x1c6c58) L?0x280'
  if [ -n "$H" ]; then
    echo "r \$t11 = 0x$H"
    echo 'dd @$t11+0x1080 L2'
    echo 'dq @$t11+0x290 L2'
    echo 'dq @$t11+0x12d0 L2'
    echo 'dq @$t11+0x1370 L2'
    echo 'dd @$t11+0x1a88 L2'
    echo '.writemem C:/kd/log/w1-gpuring-end.bin poi(@$t11+0x12d8) L?0x10000'
    echo '.catch { dq @$t11+0x3ba0 L3 }'
    echo '.catch { .if (poi(@$t11+0x3bb0) == @$t11) { .echo [GATE-A-OK]; dd @$t11+0x4040 L6; dd poi(@$t11+0x3ba0)+0x1098 L10; dq poi(@$t11+0x3ba0)+0x1178 L4 } .else { .echo [GATE-A-NO] } }'
  fi
  echo 'dq fffff780`00000008 L1'
  echo 'r $t7; r $t10'
  echo 'dd qcdxkm8250+0x1c6fc L1'
  echo 'dd qcdxkm8250+0x1c704 L1'
  echo 'dd qcdxkm8250+0x1dfa4 L2'
  echo '.catch { dd qcdxkm8250+0x2bca18 L1 }'
  echo '.catch { dd qcdxkm8250+0x3557a0 L4 }'
  echo 'k 0n24'
  echo '!locks'
  echo '.echo [W1-END-DONE]'
} > "$CMDS"
cp -f "$CMDS" $R/work/runs/w1-end.kdc
SZ=$(stat -c %s /c/kd/out.log 2>/dev/null || echo 0)
T=$(mktemp); TW=$(cygpath -m "$T")
n=0; bad=0
while IFS= read -r line || [ -n "$line" ]; do
  case "$line" in ''|'#'*) continue;; esac
  printf '%s\n' "$line" > "$T"
  KD_ALLOW_DANGER=1 $KD file "$TW" 240 > /dev/null 2>&1; rc=$?
  n=$((n+1)); [ $rc -eq 0 ] || { bad=$((bad+1)); echo "rc=$rc :: $line"; }
done < "$CMDS"
rm -f "$T" "$CMDS"
tail -c +$((SZ+1)) /c/kd/out.log > "$R/work/runs/w1-end.log"
cp -f C:/kd/log/w1-ring-*.bin C:/kd/log/w1-gpuring-end.bin "$R/work/runs/" 2>/dev/null
echo "$(date +%T) команд=$n, с ошибкой=$bad; лог: work/runs/w1-end.log"
ls -la "$R"/work/runs/w1-*.bin 2>/dev/null
$KD status 2>/dev/null | sed -n 2p
