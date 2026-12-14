#!/usr/bin/env bash
# Многократная ловля DpEvalAcpiMethod: буфер, стек, результат возврата (gu + r w0).
set -u
cd /c/elish-pc || exit 1
SSH="ssh -i secrets/elish_ed25519 -o HostKeyAlias=192.0.2.1 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=8 user@192.0.2.1"
ID='ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\0'
MARK=$(wc -c < /c/kd/out.log)

wait_break() { # ждём строки в дельте лога
  local pat="$1" tries="$2" i
  for i in $(seq 1 "$tries"); do
    if tail -c +$((MARK+1)) /c/kd/out.log | tr -d '\000' | grep -aq "$pat"; then return 0; fi
    sleep 3
  done
  return 1
}

echo "== break =="
: > /c/kd/break; sleep 8

echo "== bp =="
bash work/ops/kd-cmd.sh 'bc *; bp dxgkrnl!DpEvalAcpiMethod' 20 2>&1 | tail -3

echo "== go =="
bash work/ops/kd-cmd.sh 'g' 30 >/dev/null 2>&1 &

sleep 2
echo "== trigger (best-effort) =="
$SSH "powershell -NoProfile -Command \"Set-ItemProperty -Path 'HKLM:\\SYSTEM\\CurrentControlSet\\Services\\QCDX' -Name Start -Value 3 -Type DWord; pnputil /restart-device '$ID'\"" 2>&1 | tr -d '\000' | tail -2 || echo "[ssh unavailable - waiting for self retry]"

for n in 1 2 3 4 5; do
  MARK=$(wc -c < /c/kd/out.log)
  echo "===== waiting hit #$n ====="
  if ! wait_break "DpEvalAcpiMethod:" 60; then echo "[no hit #$n]"; break; fi
  sleep 3
  echo "--- hit #$n: stack ---"
  bash work/ops/kd-cmd.sh 'kb 8' 20 2>&1 | grep -a "qcdx\|dxgkrnl\|nt!" | head -8
  echo "--- hit #$n: regs ---"
  bash work/ops/kd-cmd.sh 'r x0 x1 x2 x3 x4 x5' 15 2>&1 | grep -a "x[0-5]=" | head -2
  echo "--- hit #$n: in-buffer db ---"
  bash work/ops/kd-cmd.sh 'db @x2 L96' 15 2>&1 | tail -7
  echo "--- hit #$n: in-buffer du ---"
  bash work/ops/kd-cmd.sh 'du @x2' 15 2>&1 | tail -3
  echo "--- hit #$n: return ---"
  bash work/ops/kd-cmd.sh 'gu' 30 2>&1 | tail -3
  bash work/ops/kd-cmd.sh 'r w0' 12 2>&1 | grep -a "w0=" | head -1
  echo "--- hit #$n: continue ---"
  bash work/ops/kd-cmd.sh 'g' 20 >/dev/null 2>&1 &
  sleep 2
done
echo "== done =="
