#!/bin/bash
set -e
D=/mnt/c/elish-pc/work/runs/hive-20261108-afterboot
cp "$D/BCD" "$D/BCD.before-bootseq"
hivexsh -w "$D/BCD" < "$D/bcd-edit.txt"
echo "--- проверка:"
hivexsh "$D/BCD" <<'EOF'
cd \Objects\{9dea862c-5cdd-4e70-acc1-f32b344d4795}\Elements\24000002
lsval
EOF
sha1sum "$D/BCD" "$D/BCD.before-bootseq" | cut -c1-60
