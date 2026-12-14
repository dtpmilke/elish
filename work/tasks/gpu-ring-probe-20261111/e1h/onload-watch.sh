#!/usr/bin/env bash
# onload-watch.sh <cmds.kd> - wait (after current log end) for the qcdx load break (sxe ld), send cmds with -Force, then g.
set -u
export MSYS_NO_PATHCONV=1
L='C:/kd/out.log'; SEND='C:/elish-pc/tools/kd-v3/kd-send.ps1'
OFF=$(stat -c %s "$L"); echo "watch from $OFF $(date +%H:%M:%S)"
for i in $(seq 1 600); do
  tail -c +$((OFF + 1)) "$L" | grep -a -q -i -E 'modload: .*qcdxkm8250|load module qcdxkm8250' && break
  sleep 1
done
tail -c +$((OFF + 1)) "$L" | grep -a -q -i -E 'modload: .*qcdxkm8250|load module qcdxkm8250' || { echo NO_LOAD_BREAK; exit 1; }
echo "load break $(date +%H:%M:%S): $(tail -c +$((OFF + 1)) "$L" | grep -a -i -E 'modload: .*qcdxkm8250|load module qcdxkm8250' | head -1)"
sleep 2
FAIL=0
while IFS= read -r line; do
  case "$line" in ''|'#'*) continue ;; esac
  R=$(powershell -NoProfile -ExecutionPolicy Bypass -File "$SEND" -Command "$line" -Force -KdDir C:/kd -TimeoutSeconds 30 2>&1 | grep -a -E '"ExitCode"' | head -1 | tr -dc '0-9')
  echo "rc=$R  ${line:0:80}"
  [ "$R" = "0" ] || FAIL=1
done < "$1"
if [ "$FAIL" = 1 ]; then echo "CMDS_FAILED: target left in break, g NOT sent"; exit 2; fi
G=$(powershell -NoProfile -ExecutionPolicy Bypass -File "$SEND" -Continue -Force -KdDir C:/kd -TimeoutSeconds 30 2>&1 | grep -a -E '"ExitCode"' | head -1 | tr -dc '0-9')
echo "g rc=$G $(date +%H:%M:%S)"
