#!/usr/bin/env bash
# e1cw-reg.sh [-Write|-Remove] — после CYCLE_READY_FOR_ARM и ДО arm-once.sh: forceactive-reg.ps1 (DxKMD\GRAPHICS ForceActive).
# в C:\elish\pkg и запускает его (без аргумента — только чтение). Лог: work/runs/e1cw-reg<суффикс>.txt.
set -u
A="${1:-}"; R=C:/elish-pc
case "$A" in ""|-Write|-Remove) ;; *) echo "STOP: аргумент только -Write или -Remove"; exit 2;; esac
IP=$(bash $R/tools/boot/wait-ssh.sh | sed -n 's/^SSH_UP ip=\([0-9.]*\).*/\1/p')
[ -n "$IP" ] || { echo "STOP: SSH не найден"; exit 1; }
echo "IP=$IP"
K="-o ConnectTimeout=15 -o HostKeyAlias=192.0.2.1 -i /c/elish-pc/secrets/elish_ed25519"
scp $K $R/work/tasks/nokd-20261115/forceactive-reg.ps1 user@$IP:/elish/pkg/ || { echo "STOP: scp"; exit 1; }
OUT=$R/work/runs/e1cw-reg${A}.txt
date +%T > $OUT
timeout 60 ssh $K user@$IP "powershell -NoProfile -ExecutionPolicy Bypass -File C:\\elish\\pkg\\forceactive-reg.ps1 $A" >> $OUT 2>&1
echo "REG_RC=$?"; grep -a -v "post-quantum\|store now\|openssh.com" $OUT
