#!/usr/bin/env bash
# kd-cmd.sh - v3 sender front-end (Git Bash, no iconv).
set -u
DIR="$(cd "$(dirname "$0")" && pwd)"
WINDIR='C:/elish-pc/tools/kd-v3'
KD_DIR="${KD_DIR:-C:/kd}"
CMD="${1:-}"
TMO="${2:-20}"
if [ -z "$CMD" ]; then echo "usage: kd-cmd.sh 'command' [timeout]"; exit 1; fi
PS="powershell -NoProfile -ExecutionPolicy Bypass"
case "$CMD" in
  status)
    $PS -File "$WINDIR/kd-status.ps1" -KdDir "$KD_DIR"; exit $? ;;
  break)
    $PS -File "$WINDIR/kdbreak.ps1" -KdDir "$KD_DIR"; exit $? ;;
  restart)
    $PS -File "$WINDIR/kd-restart.ps1" -KdDir "$KD_DIR"; exit $? ;;
  unblock)
    rm -f "$KD_DIR/blocked-request.json"; echo "[unblocked]"; exit 0 ;;
  g)
    $PS -File "$WINDIR/kd-send.ps1" -Continue -KdDir "$KD_DIR" -TimeoutSeconds "$TMO"; exit $? ;;
  *)
    $PS -File "$WINDIR/kd-send.ps1" -Command "$CMD" -KdDir "$KD_DIR" -TimeoutSeconds "$TMO"; exit $? ;;
esac
