#!/usr/bin/env bash
# e1cv-apply.sh — после CYCLE_READY_FOR_ARM и ДО arm-once.sh: копирует подписанный p1n в C:\elish\gpu
# и apply-p1n.ps1 в C:\elish\pkg, запускает установку (гейт: текущий = p1m A6F4CBF7, бэкап, Start=4).
# Лог: work/runs/e1cv-apply.log. Откат: apply-p1m из бэкапа C:\elish\gpu\backup\p1n-<время>\ (prev = p1m).
set -u
R=C:/elish-pc
SYS=$R/work/dev/signed/qcdxkm8250-s4a-p1n.sys
[ "$(sha1sum $SYS | cut -c1-40)" = c5f3778589b44f5040fec13d38ad5843eeb7ced5 ] || { echo "STOP: sha1 p1n"; exit 1; }
IP=$(bash $R/tools/boot/wait-ssh.sh | sed -n 's/^SSH_UP ip=\([0-9.]*\).*/\1/p')
[ -n "$IP" ] || { echo "STOP: SSH не найден"; exit 1; }
echo "IP=$IP"
K="-o ConnectTimeout=15 -o HostKeyAlias=192.0.2.1 -i /c/elish-pc/secrets/elish_ed25519"
scp $K $SYS user@$IP:/elish/gpu/ || { echo "STOP: scp sys"; exit 1; }
scp $K $R/work/dev/p1n/apply-p1n.ps1 user@$IP:/elish/pkg/ || { echo "STOP: scp ps1"; exit 1; }
OUT=$R/work/runs/e1cv-apply.log
date +%T > $OUT
timeout 120 ssh $K user@$IP "powershell -NoProfile -ExecutionPolicy Bypass -File C:\\elish\\pkg\\apply-p1n.ps1" >> $OUT 2>&1
echo "APPLY_RC=$?"; grep -a -v "post-quantum\|store now\|openssh.com" $OUT
grep -a -q "APPLY P1N OK\|ALREADY P1N" $OUT || { echo "STOP: apply не OK"; exit 1; }
