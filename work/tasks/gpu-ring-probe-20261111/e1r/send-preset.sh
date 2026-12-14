#!/usr/bin/env bash
# send-preset.sh <preset.kd> - отправить строки пресета вручную (обход зависшего запроса обёртки), затем g.
set -u
export MSYS_NO_PATHCONV=1
SEND='C:/elish-pc/tools/kd-v3/kd-send.ps1'
powershell -NoProfile -ExecutionPolicy Bypass -File "$SEND" -Command '.echo probe' -Force -KdDir C:/kd -TimeoutSeconds 90 2>&1 | grep -a '"ExitCode"'
F=0; N=0
while IFS= read -r line; do
  case "$line" in ''|'#'*) continue ;; esac
  N=$((N+1))
  R=$(powershell -NoProfile -ExecutionPolicy Bypass -File "$SEND" -Command "$line" -Force -KdDir C:/kd -TimeoutSeconds 60 </dev/null 2>&1 | grep -a '"ExitCode"' | tr -dc '0-9')
  [ "$R" = "0" ] || { echo "rc=$R ${line:0:60}"; F=1; }
done < "$1"
echo "lines=$N F=$F"
[ "$F" = 0 ] || { echo "PRESET_FAILED: g NOT sent"; exit 2; }
powershell -NoProfile -ExecutionPolicy Bypass -File "$SEND" -Continue -Force -KdDir C:/kd -TimeoutSeconds 30 2>&1 | grep -a '"ExitCode"'
echo "g sent $(date +%T)"
