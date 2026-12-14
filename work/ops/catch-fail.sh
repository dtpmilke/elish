#!/usr/bin/env bash
# Ловим, кто выставляет PNP_DEVICE_FAILED: bp на nt!IoInvalidateDeviceState.
set -u
cd /c/elish-pc || exit 1
SSH="ssh -i secrets/elish_ed25519 -o HostKeyAlias=192.0.2.1 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=8 user@192.0.2.1"
ID='ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\0'
MARK=$(wc -c < /c/kd/out.log)

echo "== break =="
: > /c/kd/break; sleep 8

echo "== bp =="
bash work/ops/kd-cmd.sh 'bp nt!IoInvalidateDeviceState' 20 2>&1 | tail -4

echo "== go (background) =="
bash work/ops/kd-cmd.sh 'g' 30 >/dev/null 2>&1 &
GPID=$!

sleep 2
echo "== trigger: Start=3 + restart =="
$SSH "powershell -NoProfile -Command \"Set-ItemProperty -Path 'HKLM:\\SYSTEM\\CurrentControlSet\\Services\\QCDX' -Name Start -Value 3 -Type DWord; pnputil /restart-device '$ID'\"" 2>&1 | tr -d '\000' | tail -5

sleep 18
echo "== kd delta =="
tail -c +$((MARK+1)) /c/kd/out.log | tr -d '\000' | grep -a "Breakpoint\|IoInvalidate\|qcdx\|dxgkrnl\|nt!Pnp\|failed" | tail -25
wait $GPID 2>/dev/null
echo "== stack =="
bash work/ops/kd-cmd.sh 'kb 12' 20 2>&1 | grep -a "nt!\|dxgkrnl\|qcdx" | head -14
echo "== args =="
bash work/ops/kd-cmd.sh 'r x0 x1' 12 2>&1 | grep -a "x0=\|x1=" 
echo "== done =="
