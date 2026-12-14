#!/usr/bin/env bash
# od3-arm.sh — аналог arm-once.sh для OD3: смещение out.log, fw-гейт, ровно ОДИН gpu-arm-od3.ps1
# (enable-only процедура, без restart-device). Пишет work/runs/od3-offset.txt, od3-fw.log, od3-arm.log.
# Повторно на той же загрузке не запускать.
set -u
R=C:/elish-pc
IP=$(bash $R/tools/boot/wait-ssh.sh | sed -n 's/^SSH_UP ip=\([0-9.]*\).*/\1/p')
[ -n "$IP" ] || { echo "STOP: SSH не найден"; exit 1; }
echo "IP=$IP"
SSH="ssh -o ConnectTimeout=15 -o HostKeyAlias=192.0.2.1 -i /c/elish-pc/secrets/elish_ed25519 user@$IP"
stat -c %s /c/kd/out.log > $R/work/runs/od3-offset.txt
timeout 120 $SSH 'powershell -NoProfile -ExecutionPolicy Bypass -File C:\Users\user\fw.ps1' > $R/work/runs/od3-fw.log 2>&1
echo "FW_RC=$?"; grep -a -i 'soid\|dm0h' $R/work/runs/od3-fw.log | head -4
date +%T
timeout 300 $SSH 'powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\gpu\gpu-arm-od3.ps1' > $R/work/runs/od3-arm.log 2>&1
echo "ARM_RC=$?"; date +%T
