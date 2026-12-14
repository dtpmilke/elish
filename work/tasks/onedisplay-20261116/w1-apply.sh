#!/usr/bin/env bash
# w1-apply.sh — после CYCLE_READY_FOR_ARM и ДО w1-arm.sh: копирует подписанные p1w И p1v (для отката) в C:\elish\gpu,
# apply-p1w.ps1/rollback-p1w.ps1 в C:\elish\pkg, запускает установку (гейт: текущий = p1v 3E7E8100, Start=4).
# Лог: work/runs/w1-apply.log. Откат: rollback-p1w.ps1 тем же способом (ставит C:\elish\gpu\qcdxkm8250-s4a-p1v.sys).
set -u
R=C:/elish-pc
SYS=$R/work/dev/signed/qcdxkm8250-s4a-p1w.sys
PREV=$R/work/dev/signed/qcdxkm8250-s4a-p1v.sys
[ "$(sha1sum $SYS | cut -c1-40)" = "3e4720db1033d1994e46d105fa410d3d973d037a" ] || { echo "STOP: sha1 p1w"; exit 1; }
[ "$(sha1sum $PREV | cut -c1-40)" = "3e7e81009acac3734811ad84c747d5efa4e4060e" ] || { echo "STOP: sha1 p1v (откат)"; exit 1; }
IP=$(bash $R/tools/boot/wait-ssh.sh | sed -n 's/^SSH_UP ip=\([0-9.]*\).*/\1/p')
[ -n "$IP" ] || { echo "STOP: SSH не найден"; exit 1; }
echo "IP=$IP"
K="-o ConnectTimeout=15 -o HostKeyAlias=192.0.2.1 -i /c/elish-pc/secrets/elish_ed25519"
scp $K $SYS $PREV user@$IP:/elish/gpu/ || { echo "STOP: scp sys"; exit 1; }
scp $K $R/work/dev/p1w/apply-p1w.ps1 $R/work/dev/p1w/rollback-p1w.ps1 user@$IP:/elish/pkg/ || { echo "STOP: scp ps1"; exit 1; }
OUT=$R/work/runs/w1-apply.log
date +%T > $OUT
timeout 120 ssh $K user@$IP "powershell -NoProfile -ExecutionPolicy Bypass -File C:\\elish\\pkg\\apply-p1w.ps1" >> $OUT 2>&1
echo "APPLY_RC=$?"; grep -a -v "post-quantum\|store now\|openssh.com" $OUT
grep -a -q "APPLY P1W OK\|ALREADY P1W" $OUT || { echo "STOP: apply не OK"; exit 1; }
