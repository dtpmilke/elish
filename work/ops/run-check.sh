#!/bin/bash
# Прогон: Start=3 + reboot + fastboot boot образа, затем снять PnP/события
set -u
cd /c/elish-pc
SSH="ssh -i secrets/elish_ed25519 -o HostKeyAlias=192.0.2.1 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=10 user@192.0.2.1"
IMG="C:/elish-pc/data/xe/elish-gpu/next/img/Mu-elish-v8g-zf0-resi14-mem0-ur20-lpiS3-u1.img"
SCP="scp -i secrets/elish_ed25519 -o HostKeyAlias=192.0.2.1 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null"
clean() { tr -d '\000' | grep -av "vulnerable\|openssh\|Permanently\|WARNING\|upgraded"; }
$SCP work/ops/diag-after.ps1 user@192.0.2.1:'C:/elish/diag-after.ps1' >/dev/null 2>&1

echo "=== set Start=3 + flush ==="
$SSH "powershell -NoProfile -Command \"Set-ItemProperty 'HKLM:\\SYSTEM\\CurrentControlSet\\Services\\QCDX' -Name Start -Value 3; 'Start='+(Get-ItemProperty 'HKLM:\\SYSTEM\\CurrentControlSet\\Services\\QCDX' -Name Start).Start; Write-VolumeCache -DriveLetter C\"" 2>&1 | clean | tail -3

echo "=== bootsequence + shutdown ==="
$SSH "powershell -NoProfile -ExecutionPolicy Bypass -File C:\\elish\\pkg\\seq-only.ps1; shutdown /r /t 0" 2>&1 | clean | tail -3

echo "=== poll ==="
for i in $(seq 1 60); do
  sleep 5
  if adb devices 2>/dev/null | grep -q "ELISH_SERIAL	device"; then
    echo "ADB $((i*5))s"
    adb -s ELISH_SERIAL reboot bootloader >/dev/null 2>&1
    for j in $(seq 1 20); do sleep 4; fastboot devices 2>/dev/null | grep -q ELISH_SERIAL && { echo "FASTBOOT after adb+$((j*4))s"; break; }; done
    break
  fi
  if fastboot devices 2>/dev/null | grep -q ELISH_SERIAL; then echo "FASTBOOT $((i*5))s"; break; fi
done

fastboot devices 2>&1 | grep -a ELISH_SERIAL || { echo "NO DEVICE"; exit 1; }
fastboot -s ELISH_SERIAL boot "$IMG" 2>&1 | tail -2
echo "=== wait for windows ==="
ok=""
for i in $(seq 1 60); do
  sleep 5
  if $SSH "cmd /c echo PING" 2>/dev/null | grep -q PING; then echo "SSH $((i*5))s"; ok=1; break; fi
done
[ -z "$ok" ] && { echo "SSH FAILED"; exit 1; }

echo "=== result ==="
$SSH "powershell -NoProfile -ExecutionPolicy Bypass -File C:\\elish\\diag-after.ps1" 2>&1 | clean | tail -25
echo DONE
