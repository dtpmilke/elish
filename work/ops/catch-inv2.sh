#!/usr/bin/env bash
# Полная ловля IoInvalidateDeviceState: полный стек + devobj.
set -u
cd /c/elish-pc || exit 1
MARK=$(wc -c < /c/kd/out.log)

: > /c/kd/break; sleep 6
bash work/ops/kd-cmd.sh 'bc *' 15 >/dev/null 2>&1
bash work/ops/kd-cmd.sh 'bp nt!IoInvalidateDeviceState' 20 2>&1 | tail -3
bash work/ops/kd-cmd.sh 'g' 30 >/dev/null 2>&1 &

for i in $(seq 1 40); do
  if tail -c +$((MARK+1)) /c/kd/out.log | tr -d '\000' | grep -aq "Breakpoint 0 hit"; then break; fi
  sleep 3
done
sleep 3
echo "=== FULL STACK ==="
bash work/ops/kd-cmd.sh 'kb 16' 25 2>&1 | tail -20
echo "=== DeviceObject (x0) ==="
bash work/ops/kd-cmd.sh 'r x0' 12 2>&1 | grep -a "x0="
echo "=== devobj ==="
bash work/ops/kd-cmd.sh '!devobj @x0' 15 2>&1 | tail -6
echo "=== devnode ==="
bash work/ops/kd-cmd.sh '!devnode 0xffffaf88c7508180' 15 2>&1 | tail -8
echo "== done =="
