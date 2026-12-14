#!/usr/bin/env bash
# kd-cmd.sh v3 - thin Git Bash front-end over the v3 PowerShell tools. Native programs get C:/... paths only.
#   kd-cmd.sh status                     honest status (wrapper PID + heartbeat checked)
#   kd-cmd.sh break                      confirmed break-in (exit 20 = nak_break_failed)
#   kd-cmd.sh g                          g (exit 3 = dispatched)
#   kd-cmd.sh gsafe                      g only if the target stands in break
#   kd-cmd.sh 'cmd' [timeout]            run in break, STAY in break (warns)
#   kd-cmd.sh run 'cmd' [timeout]        run, then g as a separate request
#   kd-cmd.sh mark                       print a log position token
#   kd-cmd.sh wait 'regex' [timeout] [token]   wait only in text after the token (default: now)
#   kd-cmd.sh unblock                    clear blocked-request.json
#   kd-cmd.sh prep preset.kd [extra args]      prepare for a debug boot
#   kd-cmd.sh regs x0 x1 x2              r x0, x1, x2 (valid register list form)
# Env: KD_DIR (default C:/kd).
set -u
HERE="$(cd "$(dirname "$0")" && pwd -W)"
KD_DIR="${KD_DIR:-C:/kd}"
PS="powershell -NoProfile -ExecutionPolicy Bypass"
CMD="${1:-}"
if [ -z "$CMD" ]; then echo "usage: kd-cmd.sh status|break|g|gsafe|mark|wait|unblock|prep|regs|run|'command' [timeout]"; exit 1; fi
case "$CMD" in
  status)  shift; $PS -File "$HERE/kd-status.ps1" -KdDir "$KD_DIR" "$@"; exit $? ;;
  break)   $PS -File "$HERE/kd-break.ps1" -KdDir "$KD_DIR"; exit $? ;;
  g)       $PS -File "$HERE/kd-send.ps1" -Continue -KdDir "$KD_DIR" -TimeoutSeconds "${2:-30}"; exit $? ;;
  gsafe)   $PS -File "$HERE/kd-send.ps1" -Mode ContinueIfBroken -KdDir "$KD_DIR" -TimeoutSeconds "${2:-30}"; exit $? ;;
  mark)    $PS -File "$HERE/kd-wait.ps1" -Mark -KdDir "$KD_DIR"; exit $? ;;
  wait)    $PS -File "$HERE/kd-wait.ps1" -Pattern "${2:?regex}" -TimeoutSeconds "${3:-30}" -Since "${4:-}" -KdDir "$KD_DIR"; exit $? ;;
  unblock) $PS -File "$HERE/kd-send.ps1" -Command ".echo unblock" -ClearBlock -KdDir "$KD_DIR" -TimeoutSeconds 10; exit $? ;;
  prep)    shift; P="$1"; shift; $PS -File "$HERE/kd-prep-boot.ps1" -KdDir "$KD_DIR" -Preset "$P" "$@"; exit $? ;;
  regs)    shift; echo "r $(IFS=,; echo "$*" | sed 's/,/, /g')"; exit 0 ;;
  run)     $PS -File "$HERE/kd-send.ps1" -Command "${2:?command}" -Mode ContinueAfter -KdDir "$KD_DIR" -TimeoutSeconds "${3:-30}"; exit $? ;;
  *)       $PS -File "$HERE/kd-send.ps1" -Command "$CMD" -KdDir "$KD_DIR" -TimeoutSeconds "${2:-30}"; exit $? ;;
esac
