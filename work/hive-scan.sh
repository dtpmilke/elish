#!/bin/bash
HIVE=/mnt/c/elish-pc/work/runs/hive-20261108-afterboot/SYSTEM.after
echo "=== Select ==="
printf 'cd \Select\nlsval\n' | hivexsh "$HIVE" 2>&1
echo "=== Services with StartOverride ==="
printf 'cd \ControlSet001\Services\nls\n' | hivexsh "$HIVE" 2>&1 | grep -iv '^>' > /tmp/services.txt
wc -l /tmp/services.txt
while read -r svc; do
  [ -z "$svc" ] && continue
  out=$(printf "cd \\ControlSet001\\Services\\%s\\StartOverride\nlsval\n" "$svc" | hivexsh "$HIVE" 2>&1)
  if echo "$out" | grep -q '"0"'; then
    echo "--- $svc"
    echo "$out" | grep -E '"0"|"1"|"2"|"3"'
  fi
done < /tmp/services.txt
