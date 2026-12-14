#!/usr/bin/env bash
# Ловим DpiFdoCreateSysMmAdapter: entry-аргументы и результат.
# Грабли учтены: bc * с проверкой bl, только символьные bp, один сендер за раз.
set -u
cd /c/elish-pc || exit 1
SSH="ssh -i secrets/elish_ed25519 -o HostKeyAlias=192.0.2.1 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=8 user@192.0.2.1"
ID='ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\0'

: > /c/kd/break; sleep 6
bash work/ops/kd-cmd.sh 'bc *' 15 >/dev/null 2>&1
# после bc * обязана быть пустая bl
bl_out=$(bash work/ops/kd-cmd.sh 'bl' 12 2>&1 | tr -d '\000' | grep -ac "e Disable Clear" || true)
echo "[bl entries after bc: $bl_out]"
if [ "${bl_out:-0}" != "0" ]; then echo "[ERROR: bp not cleared, abort]"; exit 1; fi

bash work/ops/kd-cmd.sh 'bp dxgkrnl!DpiFdoCreateSysMmAdapter' 18 2>&1 | tail -1
bash work/ops/kd-cmd.sh 'bp dxgkrnl!DpiFdoStartNonLdaAdapter+0x40' 18 2>&1 | tail -1

MARK=$(wc -c < /c/kd/out.log)
echo "== go =="
bash work/ops/kd-cmd.sh 'g' 30 >/dev/null 2>&1 &
sleep 20

echo "== restart device =="
$SSH "powershell -NoProfile -Command \"Set-ItemProperty -Path 'HKLM:\\SYSTEM\\CurrentControlSet\\Services\\QCDX' -Name Start -Value 3 -Type DWord; pnputil /restart-device '$ID'\"" 2>&1 | tr -d '\000' | tail -2

wait_hit() { # $1 = маркер hit-текста, $2 = таймаут итераций
  for i in $(seq 1 "${2:-80}"); do
    if tail -c +$((MARK+1)) /c/kd/out.log | tr -d '\000' | grep -aq "$1"; then echo "[hit $1 after ~$((i*3))s]"; sleep 2; return 0; fi
    sleep 3
  done
  echo "[no $1]"; return 1
}

echo "== hit #1: SysMm entry =="
if wait_hit "Breakpoint 0 hit"; then
  bash work/ops/kd-cmd.sh 'r x0 x1 x2 x3 w4 x5' 15 2>&1 | grep -a "= f\|= 0"
  echo "-- adapter struct --"
  bash work/ops/kd-cmd.sh 'dq @x0 L16' 15 2>&1 | tail -8
  echo "== go to result =="
  bash work/ops/kd-cmd.sh 'g' 30 >/dev/null 2>&1 &
fi

echo "== hit #2: after call (w0=result) =="
if wait_hit "Breakpoint 1 hit"; then
  bash work/ops/kd-cmd.sh 'r w0 x19 x20 x22' 15 2>&1 | grep -a "= f\|= 0"
fi
echo "== done =="
