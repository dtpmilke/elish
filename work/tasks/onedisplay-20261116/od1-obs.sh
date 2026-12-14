#!/usr/bin/env bash
# od1-obs.sh <label> - ТОЛЬКО ЧТЕНИЕ (прогон OD1): пути вывода Windows (QueryDisplayConfig через dispcfgtask), устройства Monitor/Display, флаги сторожа.
# Без снимков экрана. Лог: work/runs/od1-obs-<label>.log.
set -u
L="${1:?label}"; R=C:/elish-pc; H=$R/work/tasks/onedisplay-20261116; T=$R/work/tasks/gpu-ring-probe-20261111/tools
IP=$(bash $R/tools/boot/wait-ssh.sh | sed -n 's/^SSH_UP ip=\([0-9.]*\).*/\1/p')
[ -n "$IP" ] || { echo "STOP: SSH не найден"; exit 1; }
echo "IP=$IP"
K="-o ConnectTimeout=15 -o HostKeyAlias=192.0.2.1 -i /c/elish-pc/secrets/elish_ed25519"
scp $K $T/dispcfg.ps1 $T/dispcfgtask.ps1 $H/od1-obs.ps1 user@$IP:/elish/gpu/ || { echo "STOP: scp"; exit 1; }
OUT=$R/work/runs/od1-obs-$L.log
date +%T > $OUT
timeout 90 ssh $K user@$IP "powershell -NoProfile -ExecutionPolicy Bypass -File C:\\elish\\gpu\\od1-obs.ps1 -Label $L" >> $OUT 2>&1
echo "OBS_RC=$?"
grep -a -v "post-quantum\|store now\|openssh.com" $OUT | tr -d '\r'
