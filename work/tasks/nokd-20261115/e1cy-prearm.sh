#!/usr/bin/env bash
# e1cy-prearm.sh - после CYCLE_READY_FOR_ARM и ДО arm-once.sh прогона E1cy:
#  1) удаляет оставшийся от E1cx ключ DxKMD\GRAPHICS\A6x\Preemption (dxkmd-reg.sh ... -Remove) и читает его повторно (должен отсутствовать);
#  2) копирует и запускает diag-display.ps1 (только чтение: адаптеры, мониторы, питание, таймаут экрана, версии файлов пакета qcdx).
# Логи: work/runs/e1cy-reg-Preemption-remove.txt, work/runs/e1cy-reg-Preemption.txt, work/runs/e1cy-diag-display.txt.
# Запуск: bash work/tasks/nokd-20261115/e1cy-prearm.sh   (результат смотреть глазами: REG_RC=0, во втором чтении значения нет, DIAG_RC=0)
set -u
R=C:/elish-pc; D=$R/work/tasks/nokd-20261115
echo "== 1. удаление Preemption"
bash $D/dxkmd-reg.sh e1cy GRAPHICS/A6x Preemption -Remove
echo "== 2. повторное чтение (значения быть не должно)"
bash $D/dxkmd-reg.sh e1cy GRAPHICS/A6x Preemption
echo "== 3. diag-display (только чтение)"
IP=$(bash $R/tools/boot/wait-ssh.sh | sed -n 's/^SSH_UP ip=\([0-9.]*\).*/\1/p')
[ -n "$IP" ] || { echo "STOP: SSH не найден"; exit 1; }
K="-o ConnectTimeout=15 -o HostKeyAlias=192.0.2.1 -i /c/elish-pc/secrets/elish_ed25519"
scp $K $D/diag-display.ps1 user@$IP:/elish/pkg/ || { echo "STOP: scp diag-display"; exit 1; }
OUT=$R/work/runs/e1cy-diag-display.txt
date +%T > $OUT
timeout 120 ssh $K user@$IP 'powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\pkg\diag-display.ps1' >> $OUT 2>&1
echo "DIAG_RC=$?"; grep -a -v "post-quantum\|store now\|openssh.com" $OUT | cut -c1-200
