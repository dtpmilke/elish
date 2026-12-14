#!/usr/bin/env bash
# fwt1-apply.sh — после CYCLE_READY_FOR_ARM и ДО fwt1-arm.sh: копирует подписанные p1y-fwt1 И p1x (откат) в C:\elish\gpu,
# apply-p1y-fwt1.ps1/rollback-p1y-fwt1.ps1 в C:\elish\pkg, запускает установку (гейт: текущий = p1x 1E2BEA09, Start=4).
# Лог: work/runs/fwt1-apply.log. Откат: rollback-p1y-fwt1.ps1 тем же способом.
set -u
R=C:/elish-pc; T=$R/work/tasks/gmu-fwt1-20261117
SYS=$R/work/dev/signed/qcdxkm8250-s4a-p1y-fwt1.sys
PREV=$R/work/dev/signed/qcdxkm8250-s4a-p1x.sys
[ "$(sha1sum $SYS | cut -c1-40)" = "e6d9cdd2f7d80734d34a5a213f3636d38d368a72" ] || { echo "STOP: sha1 p1y-fwt1"; exit 1; }
[ "$(sha1sum $PREV | cut -c1-40)" = "1e2bea090aa2bfaa3925cdaae9d50b048a19b931" ] || { echo "STOP: sha1 p1x (откат)"; exit 1; }
IP=$(bash $R/tools/boot/wait-ssh.sh | sed -n 's/^SSH_UP ip=\([0-9.]*\).*/\1/p')
[ -n "$IP" ] || { echo "STOP: SSH не найден"; exit 1; }
echo "IP=$IP"
K="-o ConnectTimeout=15 -o HostKeyAlias=192.0.2.1 -i /c/elish-pc/secrets/elish_ed25519"
scp $K $SYS $PREV user@$IP:/elish/gpu/ || { echo "STOP: scp sys"; exit 1; }
scp $K $T/apply-p1y-fwt1.ps1 $T/rollback-p1y-fwt1.ps1 user@$IP:/elish/pkg/ || { echo "STOP: scp ps1"; exit 1; }
OUT=$R/work/runs/fwt1-apply.log
date +%T > $OUT
timeout 120 ssh $K user@$IP "powershell -NoProfile -ExecutionPolicy Bypass -File C:\\elish\\pkg\\apply-p1y-fwt1.ps1" >> $OUT 2>&1
echo "APPLY_RC=$?"; grep -a -v "post-quantum\|store now\|openssh.com" $OUT
grep -a -q "APPLY P1Y-FWT1 OK\|ALREADY P1Y" $OUT || { echo "STOP: apply не OK"; exit 1; }
