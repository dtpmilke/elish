#!/usr/bin/env bash
# READ-ONLY scan of offline SYSTEM hive via hivexsh (no -w flag anywhere).
set -u
H=/mnt/c/elish-pc/work/runs/hive-20261108-fix2/SYSTEM
OUT=/mnt/c/elish-pc/work/runs/hive-20261108-fix2/scan_out
rm -rf "$OUT"; mkdir -p "$OUT/chunks"

printf 'cd \\ControlSet001\\Services\nls\n' | hivexsh "$H" > "$OUT/svcs.txt" 2>"$OUT/svcs.err"
echo "services: $(wc -l < "$OUT/svcs.txt")"

scan() {
  local s="$1"
  local h
  h=$(printf '%s' "$s" | md5sum | cut -c1-16)
  {
    echo "### $s"
    printf 'cd \\ControlSet001\\Services\\%s\nlsval Start\n' "$s" | hivexsh "$H" 2>&1 | sed 's/^/START|/'
    printf 'cd \\ControlSet001\\Services\\%s\\StartOverride\nlsval\n' "$s" | hivexsh "$H" 2>&1 | sed 's/^/SO|/'
  } > "$OUT/chunks/$h.txt"
}
export -f scan
export H OUT

xargs -a "$OUT/svcs.txt" -d '\n' -P 8 -I{} bash -c 'scan "$1"' _ {}
cat "$OUT/chunks"/*.txt > "$OUT/all.txt"
echo "blocks: $(grep -c '^###' "$OUT/all.txt")"
