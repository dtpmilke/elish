#!/usr/bin/env bash
# DRAFT, DO NOT RUN without the coordinator: option 1 of onedisplay-20261116/PLAN.md (registry lever, no signature).
# onedisp-reg.sh <tag> read|apply|rollback
#   read     - read-only dump (qcdx sha1, Start, DxKMD tree) - run first, gate: QCDX Start = 4 and the expected sys sha1
#   apply    - HKLM\SOFTWARE\QCOM\Drivers\DxKMD\DISPLAY\DisableExternal = 4 (bit2 = platform display type 6)
#   rollback - remove only this value (empty DISPLAY key is removed by dxkmd-reg.ps1)
# Order inside the debug cycle (docs/COMMANDS.md:338): after CYCLE_READY_FOR_ARM and BEFORE arm-once.sh (registry is read at StartDevice).
# apply/rollback change anything only when ONEDISP_GO=1 is set; otherwise they print the command.
set -u
TAG="${1:?tag}"; MODE="${2:?read|apply|rollback}"
R=C:/elish-pc
REG="bash $R/work/tasks/nokd-20261115/dxkmd-reg.sh"
case "$MODE" in
  read)     $REG "$TAG" DISPLAY DisableExternal ;;
  apply)
    if [ "${ONEDISP_GO:-0}" = 1 ]; then $REG "$TAG" DISPLAY DisableExternal 4
    else echo "DRY: $REG $TAG DISPLAY DisableExternal 4  (set ONEDISP_GO=1 to run)"; fi ;;
  rollback)
    if [ "${ONEDISP_GO:-0}" = 1 ]; then $REG "$TAG" DISPLAY DisableExternal -Remove
    else echo "DRY: $REG $TAG DISPLAY DisableExternal -Remove  (set ONEDISP_GO=1 to run)"; fi ;;
  *) echo "usage: onedisp-reg.sh <tag> read|apply|rollback"; exit 2 ;;
esac
