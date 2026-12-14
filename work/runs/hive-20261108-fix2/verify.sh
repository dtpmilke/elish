#!/bin/bash
H=/mnt/c/elish-pc/work/runs/hive-20261108-fix2/SYSTEM.fixed
echo "--- оставшиеся StartOverride (должно быть пусто):"
printf 'cd \\ControlSet001\\Services\nls\n' | hivexsh "$H" | while read -r s; do
  printf 'cd \\ControlSet001\\Services\\%s\nls\n' "$s" | hivexsh "$H" | grep -qx StartOverride && echo "ОСТАЛСЯ: $s"
done
echo "--- спот-чек (Start должен быть dword:00000000):"
for s in qcgpio_i QcTrEE_i pci; do
  echo "== $s"
  printf 'cd \\ControlSet001\\Services\\%s\nlsval Start\n' "$s" | hivexsh "$H"
done
