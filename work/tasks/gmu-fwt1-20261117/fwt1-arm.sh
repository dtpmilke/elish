#!/usr/bin/env bash
# fwt1-arm.sh — аналог w1-arm.sh для FWT1 (как OD3): смещение out.log, fw-гейт, ровно ОДИН gpu-arm-od3.ps1
# (enable-only процедура, без restart-device). Пишет work/runs/fwt1-offset.txt, fwt1-fw.log, fwt1-arm.log.
# Повторно на той же загрузке не запускать.
set -u
R=C:/elish-pc
IP=$(bash $R/tools/boot/wait-ssh.sh | sed -n 's/^SSH_UP ip=\([0-9.]*\).*/\1/p')
[ -n "$IP" ] || { echo "STOP: SSH не найден"; exit 1; }
echo "IP=$IP"
SSH="ssh -o ConnectTimeout=15 -o HostKeyAlias=192.0.2.1 -i /c/elish-pc/secrets/elish_ed25519 user@$IP"
GA=$R/work/tasks/onedisplay-20261116/gpu-arm-od3.ps1
[ "$(sha1sum $GA | cut -c1-40)" = "$(cat $R/work/runs/fwt1-gpuarm-sha1.txt 2>/dev/null)" ] || { echo "STOP: sha1 gpu-arm-od3.ps1 != fwt1-gpuarm-sha1.txt"; exit 1; }
scp -o ConnectTimeout=15 -o HostKeyAlias=192.0.2.1 -i /c/elish-pc/secrets/elish_ed25519 $GA user@$IP:/elish/gpu/ || { echo "STOP: scp gpu-arm-od3.ps1"; exit 1; }
N=$(grep -a -c '^\[RING-DONE\]' /c/kd/out.log)
[ "$N" = "0" ] || { echo "STOP: qcdx уже стартовал до arm ([RING-DONE]=$N) — arm не делать, записать"; exit 1; }
stat -c %s /c/kd/out.log > $R/work/runs/fwt1-offset.txt
timeout 120 $SSH 'powershell -NoProfile -ExecutionPolicy Bypass -File C:\Users\user\fw.ps1' > $R/work/runs/fwt1-fw.log 2>&1
echo "FW_RC=$?"; grep -a -i 'soid\|dm0h' $R/work/runs/fwt1-fw.log | head -4
date +%T
timeout 300 $SSH 'powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\gpu\gpu-arm-od3.ps1' > $R/work/runs/fwt1-arm.log 2>&1
echo "ARM_RC=$?"; date +%T
