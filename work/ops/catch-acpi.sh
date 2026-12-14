#!/usr/bin/env bash
# Ловим вход в DpEvalAcpiMethod: какой метод вызывается и какие аргументы.
set -u
cd /c/elish-pc || exit 1
SSH="ssh -i secrets/elish_ed25519 -o HostKeyAlias=192.0.2.1 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=8 user@192.0.2.1"
ID='ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\0'
MARK=$(wc -c < /c/kd/out.log)

echo "== break =="
: > /c/kd/break; sleep 8

echo "== bp =="
bash work/ops/kd-cmd.sh 'bc *; bp dxgkrnl!DpEvalAcpiMethod' 20 2>&1 | tail -4

echo "== go (background) =="
bash work/ops/kd-cmd.sh 'g' 30 >/dev/null 2>&1 &
GPID=$!

sleep 2
echo "== trigger =="
$SSH "powershell -NoProfile -Command \"Set-ItemProperty -Path 'HKLM:\\SYSTEM\\CurrentControlSet\\Services\\QCDX' -Name Start -Value 3 -Type DWord; pnputil /restart-device '$ID'\"" 2>&1 | tr -d '\000' | tail -4

sleep 20
echo "== kd delta =="
tail -c +$((MARK+1)) /c/kd/out.log | tr -d '\000' | grep -a "Breakpoint\|DpEval\|IoInvalidate\|failed" | tail -8
echo "== regs =="
bash work/ops/kd-cmd.sh 'r' 15 2>&1 | grep -a "x0=\|x1=\|x2=\|x3=\|x4=\|x5=\|lr=" | head -8
echo "== in-buffer =="
bash work/ops/kd-cmd.sh 'db poi(@x2) L64' 15 2>&1 | tail -6
bash work/ops/kd-cmd.sh 'du poi(@x3)' 12 2>&1 | tail -3
wait $GPID 2>/dev/null
echo "== done =="
