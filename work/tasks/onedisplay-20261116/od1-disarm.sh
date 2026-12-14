#!/usr/bin/env bash
# od1-disarm.sh - конец прогона OD1, пока жив SSH: штатный gpu-arm.ps1 -Disarm (Start=4, удаляет C:\elish\gpu\armed), затем показывает флаги.
# Зачем: после ручного arm без gpu-ok флаг armed остаётся; на следующей загрузке Windows сторож v1 через ~10 с отключит GPU0 и перезагрузит планшет.
# gpu-ok и сам сторож НЕ трогает. Лог: work/runs/od1-disarm.log.
set -u
R=C:/elish-pc
IP=$(bash $R/tools/boot/wait-ssh.sh | sed -n 's/^SSH_UP ip=\([0-9.]*\).*/\1/p')
[ -n "$IP" ] || { echo "STOP: SSH не найден - armed остаётся (см. RUN-OD1.md, «Сторож»)"; exit 1; }
K="-o ConnectTimeout=15 -o HostKeyAlias=192.0.2.1 -i /c/elish-pc/secrets/elish_ed25519"
OUT=$R/work/runs/od1-disarm.log
date +%T > $OUT
timeout 60 ssh $K user@$IP 'powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\gpu\gpu-arm.ps1 -Disarm' >> $OUT 2>&1
echo "DISARM_RC=$?" | tee -a $OUT
timeout 60 ssh $K user@$IP 'powershell -NoProfile -Command "if (Test-Path C:\elish\gpu\armed) { ''armed: PRESENT'' } else { ''armed: absent'' }; if (Test-Path C:\elish\gpu\gpu-ok) { ''gpu-ok: PRESENT'' } else { ''gpu-ok: absent'' }; ''Start='' + (Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\QCDX).Start"' >> $OUT 2>&1
grep -a -v "post-quantum\|store now\|openssh.com" $OUT | tr -d '\r'
