#!/usr/bin/env bash
# Ловля входа в error-epilog DpiFdoStartAdapter (+0x15e4): снять w21 и контекст.
set -u
cd /c/elish-pc || exit 1
MARK=$(wc -c < /c/kd/out.log)

: > /c/kd/break; sleep 6
bash work/ops/kd-cmd.sh 'bc *' 15 >/dev/null 2>&1
bash work/ops/kd-cmd.sh 'bp dxgkrnl!DpiFdoStartAdapter+0x15e4' 20 2>&1 | tail -3
bash work/ops/kd-cmd.sh 'g' 30 >/dev/null 2>&1 &

for i in $(seq 1 60); do
  if tail -c +$((MARK+1)) /c/kd/out.log | tr -d '\000' | grep -aq "Breakpoint 0 hit"; then break; fi
  sleep 3
done
sleep 3
echo "=== regs (error code w21) ==="
bash work/ops/kd-cmd.sh 'r w20 w21 w12 x19 x22' 15 2>&1 | grep -a "w\|x"
echo "=== stack ==="
bash work/ops/kd-cmd.sh 'kb 10' 20 2>&1 | tail -12
echo "=== adapter ext flags ==="
bash work/ops/kd-cmd.sh 'db @x22 L256' 15 2>&1 | tail -20
echo "== done =="
