#!/usr/bin/env bash
# Ловим вход в DriverEntry qcdxkm8250 при рестарте устройства.
set -u
cd /c/elish-pc || exit 1
SSH="ssh -i secrets/elish_ed25519 -o HostKeyAlias=192.0.2.1 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=8 user@192.0.2.1"
ID='ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\0'
MARK=$(wc -c < /c/kd/out.log)

echo "== break =="
: > /c/kd/break; sleep 10

echo "== sxe ld + bp entry =="
bash work/ops/kd-cmd.sh 'bc *; sxd ud; sxd iml; sxe -c ".echo [ENTRY]; bp qcdxkm8250+0x1335f0; sxd ld:qcdxkm8250; g" ld:qcdxkm8250' 25 | tail -5

echo "== go (background) =="
bash work/ops/kd-cmd.sh 'g' 30 >/dev/null 2>&1 &
GPID=$!

sleep 2
echo "== trigger: Start=3 + restart device =="
$SSH "powershell -NoProfile -Command \"Set-ItemProperty -Path 'HKLM:\\SYSTEM\\CurrentControlSet\\Services\\QCDX' -Name Start -Value 3 -Type DWord; (Get-ItemProperty 'HKLM:\\SYSTEM\\CurrentControlSet\\Services\\QCDX').Start; pnputil /restart-device '$ID'\"" 2>&1 | tr -d '\000' | tail -6

sleep 20
echo "== kd delta =="
tail -c +$((MARK+1)) /c/kd/out.log | tr -d '\000' | grep -a "ENTRY\|Break instruction\|qcdx\|Unload module\|DriverEntry" | tail -20
wait $GPID 2>/dev/null
echo "== done =="
