set -eu
test "$(getprop ro.serialno):$(getprop ro.product.device):$(getprop sys.boot_completed)" = ELISH_SERIAL:elish:1
d=/dev/block/by-name/win
test "$(readlink -f "$d")" = /dev/block/sda36
if grep -E 'sda36 |by-name/win ' /proc/mounts; then exit 31; fi
readnum() {
  v=$(dd if="$d" bs=4096 skip="${block:-0}" count=1 2>/dev/null | od -An -tu"$2" -N "$2" -j "$1" | tr -d '[:space:]')
  test -n "$v" || exit 33
  echo "$v"
}
test "$(readnum 3 4)" = 1397118030
bps=$(readnum 11 2)
spc=$(readnum 13 1)
mft=$(readnum 48 8)
code=$(readnum 64 1)
if [ "$code" -gt 128 ]; then size=$((1 << (256-code))); else size=$((code*bps*spc)); fi
test "$size" = 1024 || test "$size" = 4096
test "$bps:$spc:$mft:$size" = 4096:1:786432:1024
block=$mft
base=$((3*size))
test "$(readnum "$base" 4)" = 1162627398
test "$(readnum "$((base+44))" 4)" = 3
off=$(readnum "$((base+20))" 2)
while [ "$off" -ge 40 ] && [ "$off" -lt "$((size-36))" ]; do
  p=$((base+off))
  kind=$(readnum "$p" 4)
  len=$(readnum "$((p+4))" 4)
  test "$len" -ge 24 && test "$((len+off))" -le "$size" || exit 34
  if [ "$kind" = 112 ]; then
    test "$(readnum "$((p+8))" 1)" = 0
    rel=$(readnum "$((p+20))" 2)
    test "$((rel+12))" -le "$len"
    flags=$(readnum "$((p+rel+10))" 2)
    echo "NTFS_VOLUME_FLAGS=$flags"
    test "$flags" = 0
    exit 0
  fi
  off=$((off+len))
done
exit 35
