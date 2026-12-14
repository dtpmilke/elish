#!/usr/bin/env bash
# e1da-apply.sh — после CYCLE_READY_FOR_ARM и ДО arm-once.sh: копирует подписанный p1q в C:\elish\gpu
# и apply-p1q.ps1 в C:\elish\pkg, запускает установку (гейт: текущий = p1n C5F37785, бэкап, Start=4; p1q = p1n + Alignment ≥ 64 КиБ).
# Лог: work/runs/e1da-apply.log. Откат: work/dev/p1q/rollback-p1q.ps1 тем же способом (ставит C:\elish\gpu\qcdxkm8250-s4a-p1n.sys).
set -u
R=C:/elish-pc
SYS=$R/work/dev/signed/qcdxkm8250-s4a-p1q.sys
SHA=${E1DA_P1Q_SHA1:?задать sha1 подписанного p1q}
[ "$(sha1sum $SYS | cut -c1-40)" = "$SHA" ] || { echo "STOP: sha1 p1q"; exit 1; }
IP=$(bash $R/tools/boot/wait-ssh.sh | sed -n 's/^SSH_UP ip=\([0-9.]*\).*/\1/p')
[ -n "$IP" ] || { echo "STOP: SSH не найден"; exit 1; }
echo "IP=$IP"
K="-o ConnectTimeout=15 -o HostKeyAlias=192.0.2.1 -i /c/elish-pc/secrets/elish_ed25519"
scp $K $SYS user@$IP:/elish/gpu/ || { echo "STOP: scp sys"; exit 1; }
scp $K $R/work/dev/p1q/apply-p1q.ps1 $R/work/dev/p1q/rollback-p1q.ps1 user@$IP:/elish/pkg/ || { echo "STOP: scp ps1"; exit 1; }
OUT=$R/work/runs/e1da-apply.log
date +%T > $OUT
timeout 120 ssh $K user@$IP "powershell -NoProfile -ExecutionPolicy Bypass -File C:\\elish\\pkg\\apply-p1q.ps1" >> $OUT 2>&1
echo "APPLY_RC=$?"; grep -a -v "post-quantum\|store now\|openssh.com" $OUT
grep -a -q "APPLY P1Q OK\|ALREADY P1Q" $OUT || { echo "STOP: apply не OK"; exit 1; }
