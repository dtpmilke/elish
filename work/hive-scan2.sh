#!/bin/bash
HIVE=/mnt/c/elish-pc/work/runs/hive-20261108-afterboot/SYSTEM.after
for svc in qcgpio_i QcTrEE_i pci qcgpio QcTrEE qcpmic qcscm qcspmi QCRPEN; do
  echo "--- $svc"
  printf "cd \\ControlSet001\\Services\\%s\nlsval\n" "$svc" | hivexsh "$HIVE" 2>&1 | grep -E '^\s*"(Start|Type|ErrorControl|Group)"' || echo "(нет ключа?)"
done
