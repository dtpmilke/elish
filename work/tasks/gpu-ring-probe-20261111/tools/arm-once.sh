#!/usr/bin/env bash
# arm-once.sh <tag> — после CYCLE_READY_FOR_ARM: смещение C:/kd/out.log, fw-гейт, ровно ОДИН gpu-arm (COMMANDS §8).
# Пишет work/runs/<tag>-offset.txt, <tag>-fw.log, <tag>-arm.log. Повторно на той же загрузке не запускать.
set -u
T="${1:?tag}"; R=C:/elish-pc
# IP планшета плавает (.205/.206/.207, MAC 02:00:00:00:00:00) — берём рабочий из wait-ssh.sh, не хардкодим
IP=$(bash $R/tools/boot/wait-ssh.sh | sed -n 's/^SSH_UP ip=\([0-9.]*\).*/\1/p')
[ -n "$IP" ] || { echo "STOP: SSH не найден"; exit 1; }
echo "IP=$IP"
SSH="ssh -o ConnectTimeout=15 -o HostKeyAlias=192.0.2.1 -i /c/elish-pc/secrets/elish_ed25519 user@$IP"
stat -c %s /c/kd/out.log > $R/work/runs/$T-offset.txt
timeout 120 $SSH 'powershell -NoProfile -ExecutionPolicy Bypass -File C:\Users\user\fw.ps1' > $R/work/runs/$T-fw.log 2>&1
echo "FW_RC=$?"; grep -a -i 'soid\|dm0h' $R/work/runs/$T-fw.log | head -4
date +%T
timeout 300 $SSH 'powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\gpu\gpu-arm.ps1' > $R/work/runs/$T-arm.log 2>&1
echo "ARM_RC=$?"; date +%T
