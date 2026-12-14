#!/usr/bin/env bash
# g -> ждём boot -> restart-device -> ловим вход в error-epilog (+0x15e4), снимаем w21 и стек.
set -u
cd /c/elish-pc || exit 1
SSH="ssh -i secrets/elish_ed25519 -o HostKeyAlias=192.0.2.1 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=8 user@192.0.2.1"
ID='ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\0'

# bp уже стоит (bl показал 0 e ... +0x15e4) — но переставим на чистоту
: > /c/kd/break; sleep 6
bash work/ops/kd-cmd.sh 'bc *' 15 >/dev/null 2>&1
bash work/ops/kd-cmd.sh 'bp dxgkrnl!DpiFdoStartAdapter+0x15e4' 20 2>&1 | tail -2

MARK=$(wc -c < /c/kd/out.log)
echo "== go =="
bash work/ops/kd-cmd.sh 'g' 30 >/dev/null 2>&1 &

echo "== wait boot (ssh) =="
alive=0
for i in $(seq 1 40); do
  if $SSH "echo ALIVE" 2>/dev/null | grep -q ALIVE; then alive=1; echo "[ssh alive after ~$((i*10))s]"; break; fi
  sleep 10
done
[ "$alive" = 1 ] || { echo "[ssh never came up]"; exit 1; }
sleep 15

echo "== restart device =="
$SSH "powershell -NoProfile -Command \"Set-ItemProperty -Path 'HKLM:\\SYSTEM\\CurrentControlSet\\Services\\QCDX' -Name Start -Value 3 -Type DWord; pnputil /restart-device '$ID'\"" 2>&1 | tr -d '\000' | tail -3

echo "== wait bp hit =="
hit=0
for i in $(seq 1 60); do
  if tail -c +$((MARK+1)) /c/kd/out.log | tr -d '\000' | grep -aq "Breakpoint 0 hit"; then hit=1; echo "[hit after ~$((i*3))s]"; break; fi
  sleep 3
done
[ "$hit" = 1 ] || { echo "[no hit]"; exit 1; }
sleep 3

echo "=== regs ==="
bash work/ops/kd-cmd.sh 'r w12 w20 w21 w22 x19 x22 x0 x1 x2 x3 x4' 18 2>&1 | grep -a "= f\|= 0"
echo "=== stack ==="
bash work/ops/kd-cmd.sh 'kb 12' 22 2>&1 | tail -14
echo "=== ext dump (x19 first 0x500) ==="
bash work/ops/kd-cmd.sh 'db @x19+0x440 L192' 18 2>&1 | tail -14
echo "== done =="
