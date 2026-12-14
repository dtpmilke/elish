#!/usr/bin/env bash
# e1db-apply.sh — после CYCLE_READY_FOR_ARM и ДО arm-once.sh: копирует подписанный p1r в C:\elish\gpu
# и apply-p1r.ps1 в C:\elish\pkg, запускает установку (гейт: текущий = p1q D2C3F8BA, бэкап, Start=4; p1r = p1q + WAIT_FOR_ME + CACHE_INVALIDATE после смены корня).
# Лог: work/runs/e1db-apply.log. Откат: work/dev/p1r/rollback-p1r.ps1 тем же способом (ставит C:\elish\gpu\qcdxkm8250-s4a-p1q.sys).
set -u
R=C:/elish-pc
SYS=$R/work/dev/signed/qcdxkm8250-s4a-p1r.sys
SHA=${E1DB_P1R_SHA1:?задать sha1 подписанного p1r}
[ "$(sha1sum $SYS | cut -c1-40)" = "$SHA" ] || { echo "STOP: sha1 p1r"; exit 1; }
IP=$(bash $R/tools/boot/wait-ssh.sh | sed -n 's/^SSH_UP ip=\([0-9.]*\).*/\1/p')
[ -n "$IP" ] || { echo "STOP: SSH не найден"; exit 1; }
echo "IP=$IP"
K="-o ConnectTimeout=15 -o HostKeyAlias=192.0.2.1 -i /c/elish-pc/secrets/elish_ed25519"
scp $K $SYS user@$IP:/elish/gpu/ || { echo "STOP: scp sys"; exit 1; }
scp $K $R/work/dev/p1r/apply-p1r.ps1 $R/work/dev/p1r/rollback-p1r.ps1 user@$IP:/elish/pkg/ || { echo "STOP: scp ps1"; exit 1; }
OUT=$R/work/runs/e1db-apply.log
date +%T > $OUT
timeout 120 ssh $K user@$IP "powershell -NoProfile -ExecutionPolicy Bypass -File C:\\elish\\pkg\\apply-p1r.ps1" >> $OUT 2>&1
echo "APPLY_RC=$?"; grep -a -v "post-quantum\|store now\|openssh.com" $OUT
grep -a -q "APPLY P1R OK\|ALREADY P1R" $OUT || { echo "STOP: apply не OK"; exit 1; }
