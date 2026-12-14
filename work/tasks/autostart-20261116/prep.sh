#!/usr/bin/env bash
# prep.sh <tag> snapshot|arm|cancel|alive — ЧЕРНОВИК 2026-11-16, НЕ ПРОВЕРЕНО НА УСТРОЙСТВЕ. Работает по SSH с ЖИВОЙ Windows (обычная загрузка, Start=4).
#   snapshot : копирует скрипты в C:\elish\pkg и запускает autostart-snapshot.ps1 (только чтение).
#   arm      : нужен AUTOSTART_CONFIRM=yes. Порядок: scp + снимок (если не вышло - ничего не взведено) -> маркер work/runs/AUTOSTART-PENDING (state=ARMED)
#              -> autostart-prep.ps1 -Arm -Reboot (Start=3 + откат при любом исключении + shutdown /r /t 3 ВНУТРИ ps1).
#              REBOOT_SENT печатается только при rc=0 и строках READY+REBOOT_SCHEDULED. Нет READY/REBOOT_SCHEDULED => автоматический cancel (если SSH жив).
#   cancel   : cancel ПЕРВЫМ (до снимка): autostart-prep.ps1 -Cancel. Подтверждение = rc=0 + строки 'CANCEL: Start=4', 'FLUSH: ok', 'STARTOVERRIDE: absent'.
#              Только подтверждённый cancel удаляет маркер AUTOSTART-PENDING. Ошибка scp не мешает cancel (берётся файл, уже лежащий на планшете).
#   alive    : один быстрый проход по IP без повторов; печатает SSH_UP ip=..., rc 0/1.
# Логи: work/runs/<tag>-prep-<mode>.log. Коды: 0 успех; 1 отказ/не подтверждено; 2 неопределённо (arm).
set -u
TAG="${1:?tag}"; MODE="${2:?snapshot|arm|cancel|alive}"
R=C:/elish-pc; T=$R/work/tasks/autostart-20261116; RUNS="${AUTOSTART_RUNS:-$R/work/runs}"; MARK=$RUNS/AUTOSTART-PENDING   # AUTOSTART_RUNS - только для локальных тестов
KEY=/c/elish-pc/secrets/elish_ed25519
K="-o ConnectTimeout=15 -o HostKeyAlias=192.0.2.1 -i $KEY"
if [ "$MODE" = alive ]; then
  for ip in ${ELISH_IPS:-192.0.2.1 192.0.2.1 192.0.2.1}; do
    r=$(ssh -o HostKeyAlias=192.0.2.1 -o ConnectTimeout=4 -o BatchMode=yes -i $KEY user@$ip whoami 2>/dev/null | tr -d '\r')
    [ -n "$r" ] && { echo "SSH_UP ip=$ip"; exit 0; }
  done
  exit 1
fi
OUT=$RUNS/$TAG-prep-$MODE.log; : > "$OUT"
say() { echo "$*" | tee -a "$OUT"; }
IP=""
find_ip() { IP=$(bash $R/tools/boot/wait-ssh.sh | sed -n 's/^SSH_UP ip=\([0-9.]*\).*/\1/p'); [ -n "$IP" ]; }
# RPS <file.ps1> [args]: запуск на планшете; вывод в stdout и лог; код возврата = код ssh/powershell
RPS() { timeout 120 ssh $K user@$IP "powershell -NoProfile -ExecutionPolicy Bypass -File C:\\elish\\pkg\\$1 ${2:-}" 2>&1 | grep -a -v 'post-quantum\|store now\|openssh.com' | tee -a "$OUT"; return ${PIPESTATUS[0]}; }
alive_ip() { local a; a=$(bash $T/prep.sh "$TAG" alive 2>/dev/null) || return 1; IP=$(echo "$a" | sed -n 's/^SSH_UP ip=\([0-9.]*\).*/\1/p'); [ -n "$IP" ]; }
scp_ps() { scp $K $T/autostart-snapshot.ps1 $T/autostart-prep.ps1 user@$IP:/elish/pkg/ >> "$OUT" 2>&1; }

do_cancel() {   # печатает CANCEL_CONFIRMED и снимает маркер только при полном подтверждении
  scp_ps || say "WARN: scp не удался - использую autostart-prep.ps1, уже лежащий на планшете (если есть)"
  RPS autostart-prep.ps1 -Cancel; CRC=$?
  if [ "$CRC" -eq 0 ] && grep -a -q 'CANCEL: Start=4' "$OUT" && grep -a -q 'FLUSH: ok' "$OUT" && grep -a -q 'STARTOVERRIDE: absent' "$OUT"; then
    rm -f "$MARK"; say "CANCEL_CONFIRMED (маркер AUTOSTART-PENDING снят)"; return 0
  fi
  say "CANCEL_NOT_CONFIRMED rc=$CRC (rc=3: подключ StartOverride; rc=4: flush не подтверждён). Маркер AUTOSTART-PENDING ОСТАЁТСЯ."
  grep -a -q 'CANCEL: Start=4' "$OUT" || {   # запасной путь: штатный gpu-arm.ps1 -Disarm (Start=4 без flush) - маркер всё равно остаётся
    say "FALLBACK: gpu-arm.ps1 -Disarm + reg query (БЕЗ подтверждения flush)"
    timeout 60 ssh $K user@$IP 'powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\gpu\gpu-arm.ps1 -Disarm' 2>&1 | tee -a "$OUT"
    timeout 30 ssh $K user@$IP 'reg query HKLM\SYSTEM\CurrentControlSet\Services\QCDX /v Start' 2>&1 | tee -a "$OUT"
  }
  return 1
}

case "$MODE" in
  snapshot)
    find_ip || { say "STOP: SSH не найден"; exit 1; }
    scp_ps || { say "STOP: scp"; exit 1; }
    RPS autostart-snapshot.ps1 ;;
  cancel)
    find_ip || { say "STOP: SSH не найден - cancel невозможен; маркер AUTOSTART-PENDING остаётся"; exit 1; }
    do_cancel; RC=$?
    RPS autostart-snapshot.ps1 >/dev/null 2>&1; echo "(снимок после cancel: $OUT)"
    exit $RC ;;
  arm)
    [ "${AUTOSTART_CONFIRM:-}" = yes ] || { say "STOP: нужен AUTOSTART_CONFIRM=yes (допуск пользователя на загрузку с автостартом)"; exit 1; }
    [ -e "$MARK" ] && { say "STOP: маркер AUTOSTART-PENDING уже есть ($(head -1 $MARK)): сначала cancel"; exit 1; }
    find_ip || { say "STOP: SSH не найден"; exit 1; }
    scp_ps || { say "STOP: scp (ничего не взведено)"; exit 1; }
    RPS autostart-snapshot.ps1 >/dev/null || { say "STOP: снимок не удался (ничего не взведено)"; exit 1; }
    echo "state=ARMED tag=$TAG time=$(date +%FT%T) ip=$IP" > "$MARK"   # маркер ДО взвода: любой обрыв ниже оставляет след
    RPS autostart-prep.ps1 "-Arm -Reboot"; RC=$?
    if [ "$RC" -eq 0 ] && grep -a -q '^READY' "$OUT" && grep -a -q 'REBOOT_SCHEDULED' "$OUT"; then
      say "REBOOT_SENT $(date +%T) (shutdown /r /t 3 запланирован внутри ps1; маркер AUTOSTART-PENDING остаётся до подтверждённого cancel)"; exit 0
    fi
    if grep -a -q '^READY' "$OUT" && grep -a -q 'REBOOT_SCHEDULED' "$OUT"; then
      say "ARM_UNCERTAIN rc=$RC (строки READY+REBOOT_SCHEDULED есть, обрыв ssh): жду 25 с и проверяю, жива ли Windows"
      sleep ${PREP_UNCERTAIN_WAIT:-25}
      if alive_ip; then say "Windows жива после /t 3 => перезагрузка не состоялась: cancel"; do_cancel; exit 1; fi
      say "SSH молчит: вероятно перезагрузка идёт; дождаться Android/fastboot (autostart-cycle.sh). Маркер остаётся."; exit 2
    fi
    say "ARM_FAILED rc=$RC (нет READY/REBOOT_SCHEDULED): автоматический cancel"
    if alive_ip; then do_cancel; else say "SSH не отвечает: Start мог остаться 3. Маркер остаётся; решать по PLAN.md п.3.0"; fi
    exit 1 ;;
  *) echo "STOP: режим $MODE"; exit 1 ;;
esac
