#!/usr/bin/env bash
# e1df-apply.sh — после CYCLE_READY_FOR_ARM и ДО arm-once.sh: копирует подписанные p1v И p1r (для отката) в C:\elish\gpu,
# apply-p1v.ps1/rollback-p1v.ps1 в C:\elish\pkg, запускает установку (гейт: текущий ∈ {p1s EF1A0C54, p1r 4D24049F}, Start=4; p1v = p1r + CM3_CFG=0x4052 перед стартом GMU).
# Лог: work/runs/e1df-apply.log. Откат: rollback-p1v.ps1 тем же способом (ставит C:\elish\gpu\qcdxkm8250-s4a-p1r.sys).
set -u
R=C:/elish-pc
SYS=$R/work/dev/signed/qcdxkm8250-s4a-p1v.sys
PREV=$R/work/dev/signed/qcdxkm8250-s4a-p1r.sys
SHA=${E1DF_P1V_SHA1:?задать sha1 подписанного p1v}
[ "$(sha1sum $SYS | cut -c1-40)" = "$SHA" ] || { echo "STOP: sha1 p1v"; exit 1; }
[ "$(sha1sum $PREV | cut -c1-40)" = "4d24049f07fc12a9867de5783a1910253a5b8967" ] || { echo "STOP: sha1 p1r (откат)"; exit 1; }
IP=$(bash $R/tools/boot/wait-ssh.sh | sed -n 's/^SSH_UP ip=\([0-9.]*\).*/\1/p')
[ -n "$IP" ] || { echo "STOP: SSH не найден"; exit 1; }
echo "IP=$IP"
K="-o ConnectTimeout=15 -o HostKeyAlias=192.0.2.1 -i /c/elish-pc/secrets/elish_ed25519"
scp $K $SYS $PREV user@$IP:/elish/gpu/ || { echo "STOP: scp sys"; exit 1; }
scp $K $R/work/dev/p1v/apply-p1v.ps1 $R/work/dev/p1v/rollback-p1v.ps1 user@$IP:/elish/pkg/ || { echo "STOP: scp ps1"; exit 1; }
OUT=$R/work/runs/e1df-apply.log
date +%T > $OUT
timeout 120 ssh $K user@$IP "powershell -NoProfile -ExecutionPolicy Bypass -File C:\\elish\\pkg\\apply-p1v.ps1" >> $OUT 2>&1
echo "APPLY_RC=$?"; grep -a -v "post-quantum\|store now\|openssh.com" $OUT
grep -a -q "APPLY P1V OK\|ALREADY P1V" $OUT || { echo "STOP: apply не OK"; exit 1; }
