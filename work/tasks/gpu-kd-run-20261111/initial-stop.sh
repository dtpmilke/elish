#!/usr/bin/env bash
# initial-stop.sh <preset> - wait for the NEXT initial stop (log text after start offset only), send preset lines with -Force, then g.
# Workaround for kd-v3 prep: real kd prints no prompt at the initial stop, so status never becomes break (2026-11-11).
set -u
export MSYS_NO_PATHCONV=1
PRESET="$1"
L='C:/kd/out.log'
SEND='C:/elish-pc/tools/kd-v3/kd-send.ps1'
OFF=$(stat -c %s "$L")
echo "start offset $OFF $(date +%H:%M:%S)"
for i in $(seq 1 300); do
  if tail -c +$((OFF + 1)) "$L" | grep -a -q 'nt!DebugService2'; then break; fi
  sleep 1
done
tail -c +$((OFF + 1)) "$L" | grep -a -q 'nt!DebugService2' || { echo "NO_INITIAL_STOP"; exit 1; }
echo "initial stop $(date +%H:%M:%S): $(tail -c +$((OFF + 1)) "$L" | grep -a -E 'System Uptime|Kernel base' | tr '\n' ' ')"
sleep 1
FAIL=0
while IFS= read -r line; do
  case "$line" in ''|'#'*) continue ;; esac
  R=$(powershell -NoProfile -ExecutionPolicy Bypass -File "$SEND" -Command "$line" -Force -KdDir C:/kd -TimeoutSeconds 30 2>&1 | grep -a -E '"ExitCode"' | head -1 | tr -dc '0-9')
  echo "rc=$R  ${line:0:80}"
  [ "$R" = "0" ] || FAIL=1
done < "$PRESET"
if [ "$FAIL" = 1 ]; then echo "PRESET_FAILED: target left in break, g NOT sent"; exit 2; fi
G=$(powershell -NoProfile -ExecutionPolicy Bypass -File "$SEND" -Continue -Force -KdDir C:/kd -TimeoutSeconds 30 2>&1 | grep -a -E '"ExitCode"' | head -1 | tr -dc '0-9')
echo "g rc=$G $(date +%H:%M:%S)"
