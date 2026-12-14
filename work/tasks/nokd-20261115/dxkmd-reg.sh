#!/usr/bin/env bash
# dxkmd-reg.sh <tag> <Sub> <Name> [<Value>|-Remove] — после CYCLE_READY_FOR_ARM и ДО arm-once.sh: копирует dxkmd-reg.ps1
# в C:\elish\pkg и запускает (без 4-го аргумента — только чтение). Лог: work/runs/<tag>-reg-<Name><суффикс>.txt.
# Пример: dxkmd-reg.sh e1cx GRAPHICS ForceActive -Remove ; dxkmd-reg.sh e1cx GRAPHICS/A6x Preemption 1
set -u
T="${1:?tag}"; SUB="${2:?Sub}"; NAME="${3:?Name}"; A="${4:-}"; R=C:/elish-pc
SUB_W=$(printf '%s' "$SUB" | tr '/' '\\')
case "$A" in "") ARG=""; SFX="";; -Remove) ARG="-Remove"; SFX="-remove";; *[!0-9]*) echo "STOP: значение — число или -Remove"; exit 2;; *) ARG="-Value $A"; SFX="-set$A";; esac
IP=$(bash $R/tools/boot/wait-ssh.sh | sed -n 's/^SSH_UP ip=\([0-9.]*\).*/\1/p')
[ -n "$IP" ] || { echo "STOP: SSH не найден"; exit 1; }
echo "IP=$IP"
K="-o ConnectTimeout=15 -o HostKeyAlias=192.0.2.1 -i /c/elish-pc/secrets/elish_ed25519"
scp $K $R/work/tasks/nokd-20261115/dxkmd-reg.ps1 user@$IP:/elish/pkg/ || { echo "STOP: scp"; exit 1; }
OUT=$R/work/runs/$T-reg-$NAME$SFX.txt
date +%T > $OUT
timeout 60 ssh $K user@$IP "powershell -NoProfile -ExecutionPolicy Bypass -File C:\\elish\\pkg\\dxkmd-reg.ps1 -Sub $SUB_W -Name $NAME $ARG" >> $OUT 2>&1
echo "REG_RC=$?"; grep -a -v "post-quantum\|store now\|openssh.com" $OUT
