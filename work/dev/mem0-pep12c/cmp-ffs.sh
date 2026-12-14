#!/usr/bin/env bash
# Сравнить несжатые FFS-секции (.efi/.raw/.pe32) сборки e3a1ea06 (~/Mu-Silicium/Build) и изолированной mem0-сборки.
set -euo pipefail
A=~/Mu-Silicium/Build/elishPkg/RELEASE_CLANGPDB/FV/Ffs
B=$(ls -d ~/elish-mem0.*/Mu-Silicium/Build/elishPkg/RELEASE_CLANGPDB/FV/Ffs | tail -1)
echo "A=$A"; echo "B=$B"
cd "$A"; find . -type f \( -name '*.pe32' -o -name '*.raw' -o -name '*.efi' -o -name '*.te' \) | sort > /tmp/fa
cd "$B"; find . -type f \( -name '*.pe32' -o -name '*.raw' -o -name '*.efi' -o -name '*.te' \) | sort > /tmp/fb
echo "only A: $(comm -23 /tmp/fa /tmp/fb | wc -l), only B: $(comm -13 /tmp/fa /tmp/fb | wc -l), common: $(comm -12 /tmp/fa /tmp/fb | wc -l)"
comm -12 /tmp/fa /tmp/fb | while read f; do cmp -s "$A/$f" "$B/$f" || echo "DIFF $f $(cmp -l "$A/$f" "$B/$f" 2>/dev/null | wc -l)"; done
grep -l "Disp RDump" -r "$B" 2>/dev/null | head; echo "--- в A:"; grep -l "Disp RDump" -r "$A" 2>/dev/null | head
ls -la --time-style=+%m-%d_%H:%M "$A" | head -3
