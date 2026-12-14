#!/usr/bin/env bash
# catch-sa3.sh — найти ИМЕННО ту инструкцию в dxgkrnl!DpiFdoStartAdapter,
# которая пишет 0xC0000001 (STATUS_UNSUCCESSFUL) в статус-переменную.
#
# Установлено прошлыми прогонами (work/ops/catch-sysmm*.log, /c/kd/out.log):
#   - DpiFdoCreateSysMmAdapter ВОЗВРАЩАЕТ 0 (успех) — см. hit bp1: x0=0.
#   - Провал — возврат DpiFdoStartAdapter (=0x01d2c248), код пишется через
#     указатель x5 (наблюдался ffffcf814f12300d, меняется каждую загрузку).
#   - Вход в общий epilog «adapter start failed» — StartAdapter+0x15e4,
#     lr с ветки = +0x1544 → проваливающаяся проверка прямо перед +0x1544.
#
# План: bp на entry StartAdapter → снимаем x5 → ba w8 <x5> → restart GPU →
# первый hit, после которого dd <x5> == C0000001, и есть виновник (ub назад).
# Fallback: если ba не поддержан — bp +0x15e4, ub назад от pc.
#
# Грабли учтены: bc * с проверкой bl по пустоте; ТОЛЬКО голый 'r' (множественные
# регистры 'r x0 x1' дают Syntax error в этом kd); один сендер; ack-маркеры.
set -u
cd /c/elish-pc || exit 1
IP="${1:-192.0.2.1}"
SSH="ssh -i secrets/elish_ed25519 -o HostKeyAlias=192.0.2.1 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=8 user@$IP"
ID='ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\0'

say() { echo "[catch-sa3 $(date +%H:%M:%S)] $*"; }

: > /c/kd/break; sleep 6
bash work/ops/kd-cmd.sh 'bc *' 15 >/dev/null 2>&1
bl_out=$(bash work/ops/kd-cmd.sh 'bl' 12 2>&1 | tr -d '\000' | grep -ac "e Disable Clear" || true)
say "bp after bc: $bl_out"
if [ "${bl_out:-0}" != "0" ]; then say "ERROR: bp not cleared, abort"; exit 1; fi

bash work/ops/kd-cmd.sh 'bp dxgkrnl!DpiFdoStartAdapter' 18 2>&1 | tail -1
bash work/ops/kd-cmd.sh 'bp dxgkrnl!DpiFdoStartAdapter+0x15e4' 18 2>&1 | tail -1

MARK=$(wc -c < /c/kd/out.log)
say "go"
bash work/ops/kd-cmd.sh 'g' 30 >/dev/null 2>&1 &
sleep 20

say "restart GPU device (или ждём dxgkrnl retry пассивно)"
if $SSH "hostname" >/dev/null 2>&1; then
  $SSH "powershell -NoProfile -Command \"pnputil /restart-device '$ID'\"" 2>&1 | tr -d '\000' | tail -2
else
  say "SSH недоступен — пассивный режим, ждём retry из epilog (+0x162c, 8 слотов)"
fi

wait_hit() { # $1 текст, $2 итерации
  local i
  for i in $(seq 1 "${2:-80}"); do
    if tail -c +$((MARK+1)) /c/kd/out.log | tr -d '\000' | grep -aq "$1"; then
      sleep 2; return 0
    fi
    sleep 3
  done
  return 1
}

say "wait entry hit (Breakpoint 0)"
if ! wait_hit "Breakpoint 0 hit" 240; then
  say "no entry hit; fallback: check epilog"
  wait_hit "Breakpoint 1 hit" 120 || { say "no hits at all, abort"; exit 1; }
fi

REG=$(bash work/ops/kd-cmd.sh 'r' 15 2>&1 | tr -d '\000')
echo "$REG" | grep -a 'x5=' | head -2
X5=$(echo "$REG" | sed -n 's/.*x5=\([0-9a-f]*\).*/\1/p' | head -1)
say "x5 (status ptr) = $X5"

if [ -n "$X5" ]; then
  say "set write watchpoint ba w8 $X5"
  BA_OUT=$(bash work/ops/kd-cmd.sh "ba w8 $X5" 18 2>&1 | tr -d '\000')
  echo "$BA_OUT" | tail -3
  if ! echo "$BA_OUT" | grep -qai 'error\|syntax\|^ *^'; then
    MARK2=$(wc -c < /c/kd/out.log)
    bash work/ops/kd-cmd.sh 'g' 30 >/dev/null 2>&1 &
    # ловим до 6 срабатываний: инициализации (0/SUCCESS) пропускаем,
    # первый hit с dd==C0000001 — виновник.
    for n in 1 2 3 4 5 6; do
      if wait_hit "Breakpoint 2 hit" 40; then
        bash work/ops/kd-cmd.sh "dd ${X5} L1" 12 2>&1 | tr -d '\000' | grep -a "$X5" | head -1
        bash work/ops/kd-cmd.sh 'ub @pc L8' 15 2>&1 | tr -d '\000' | tail -10
        bash work/ops/kd-cmd.sh 'r' 15 2>&1 | tr -d '\000' | grep -a 'pc=\|lr=\|x0=\|w0=' | head -4
        VAL=$(bash work/ops/kd-cmd.sh "dd ${X5} L1" 12 2>&1 | tr -d '\000' | sed -n 's/.*: *\([0-9a-f]*\).*/\1/p' | head -1)
        say "watchpoint hit #$n, status=$VAL"
        case "$VAL" in
          *c0000001*|*C0000001*) say "CULPRIT FOUND — стек:"; bash work/ops/kd-cmd.sh 'k L12' 15 2>&1 | tr -d '\000' | tail -14; exit 0;;
        esac
        MARK2=$(wc -c < /c/kd/out.log)
        bash work/ops/kd-cmd.sh 'g' 30 >/dev/null 2>&1 &
      else
        say "no more watchpoint hits"; break
      fi
    done
  else
    say "ba unsupported, fallback to epilog"
  fi
fi

# Fallback / продолжение: ловим epilog +0x15e4 и разбираем ветку назад.
say "wait epilog hit (+0x15e4)"
if wait_hit "Breakpoint 1 hit" 120; then
  bash work/ops/kd-cmd.sh 'ub @pc L24' 15 2>&1 | tr -d '\000' | tail -26
  bash work/ops/kd-cmd.sh 'r' 15 2>&1 | tr -d '\000' | grep -a 'x19=\|x20=\|x21=\|x22=\|lr=\|pc=' | head -6
  bash work/ops/kd-cmd.sh 'k L12' 15 2>&1 | tr -d '\000' | tail -14
fi
say "done"
