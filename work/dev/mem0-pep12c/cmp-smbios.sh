#!/usr/bin/env bash
set -euo pipefail
f=50A15B6F-E3A9-4192-9640-369CB367C4DESmBiosTableDxe/50A15B6F-E3A9-4192-9640-369CB367C4DESEC2.1.pe32
A=~/Mu-Silicium/Build/elishPkg/RELEASE_CLANGPDB/FV/Ffs/$f
B=$(ls -d ~/elish-mem0.*/Mu-Silicium/Build/elishPkg/RELEASE_CLANGPDB/FV/Ffs | tail -1)/$f
cmp -l "$A" "$B" || true
o=11794
for x in "$A" "$B"; do dd if="$x" bs=1 skip=$((o-24)) count=48 2>/dev/null | od -c | head -3; done
