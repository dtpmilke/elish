#!/usr/bin/env bash
# e1dc-check.sh — после CYCLE_READY_FOR_ARM и ДО arm-once.sh. Копирует startshot2.ps1 в C:\elish\gpu и e1dc-check.ps1 в C:\elish\pkg,
# затем ТОЛЬКО ЧИТАЕТ sha1 драйвера в DriverStore и QCDX Start. Ожидание: SYS_SHA1=4D24049F07FC12A9867DE5783A1910253A5B8967 (p1r), QCDX_START=4.
# Лог: work/runs/e1dc-check.log. Драйвер не меняет (E1dc = p1r без изменений).
set -u
R=C:/elish-pc; H=$R/work/tasks/nokd-20261115; EXP=4D24049F07FC12A9867DE5783A1910253A5B8967
IP=$(bash $R/tools/boot/wait-ssh.sh | sed -n 's/^SSH_UP ip=\([0-9.]*\).*/\1/p')
[ -n "$IP" ] || { echo "STOP: SSH не найден"; exit 1; }
echo "IP=$IP"
K="-o ConnectTimeout=15 -o HostKeyAlias=192.0.2.1 -i /c/elish-pc/secrets/elish_ed25519"
scp $K $H/startshot2.ps1 user@$IP:/elish/gpu/ || { echo "STOP: scp startshot2"; exit 1; }
scp $K $H/e1dc-check.ps1 user@$IP:/elish/pkg/ || { echo "STOP: scp check"; exit 1; }
OUT=$R/work/runs/e1dc-check.log
date +%T > $OUT
timeout 60 ssh $K user@$IP 'powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\pkg\e1dc-check.ps1' >> $OUT 2>&1
grep -a -v "post-quantum\|store now\|openssh.com" $OUT | tr -d '\r'
grep -a -q "SYS_SHA1=$EXP" $OUT || { echo "STOP: в DriverStore не p1r"; exit 1; }
grep -a -q "QCDX_START=4" $OUT || { echo "STOP: QCDX Start не 4"; exit 1; }
echo "CHECK OK: p1r, Start=4"
