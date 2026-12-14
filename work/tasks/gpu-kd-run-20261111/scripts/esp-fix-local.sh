#!/usr/bin/env bash
# esp-fix-local.sh <src.img> <dst.img> - LOCAL ONLY (WSL): copy ESP image, set bootsequence={kd} in its BCD (COMMANDS 3c step 2).
# Never touches the device. Source image is opened read-only.
set -eu
SRC="$1"; DST="$2"
S='/mnt/c/Users/localuser/AppData/Local/hermes/cache/scratch'
W="$(dirname "$DST")"
[ -e "$DST" ] && { echo "STOP: $DST exists"; exit 1; }
cp --reflink=auto "$SRC" "$DST"
rm -f "$W/BCD.src" "$W/BCD.new"
mcopy -n -i "$DST" ::/EFI/Microsoft/Boot/BCD "$W/BCD.src"
python3 "$S/fix-bootseq.py" "$W/BCD.src" "$W/BCD.new"
mcopy -o -i "$DST" "$W/BCD.new" ::/EFI/Microsoft/Boot/BCD
rm -f "$W/BCD.rb"
mcopy -n -i "$DST" ::/EFI/Microsoft/Boot/BCD "$W/BCD.rb"
cmp "$W/BCD.new" "$W/BCD.rb" && echo "IMAGE_BCD_READBACK_OK"
python3 "$S/inspect-bcd.py" "$W/BCD.rb" 2>&1 | grep -a -E "24000002|23000003|12000004" | head -12
echo "sha256 src: $(sha256sum "$SRC" | cut -c1-64)"
echo "sha256 dst: $(sha256sum "$DST" | cut -c1-64)"
echo "sha256 BCD.new: $(sha256sum "$W/BCD.new" | cut -c1-64)"
