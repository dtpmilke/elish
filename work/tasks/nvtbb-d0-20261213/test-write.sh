set -eu
a=../nvtbb-preflight-20261213/20261213-132139/nvtbb.sys
b=../../dev/signed/nvtbb-d0-20261213.sys
t=$(mktemp -d)
f=$t/driver
sed -n '/^write_sys() {/,/^}/p' swap.sh > "$t/write"
. "$t/write"
cp "$a" "$f"
write_sys "$b"
cmp "$b" "$f"
write_sys "$a"
cmp "$a" "$f"
for n in 1 3 5; do
    dd if="$b" of="$f" bs=65536 count=$n conv=notrunc
    if cmp -s "$a" "$f"; then exit 23; fi
    write_sys "$a"
    cmp "$a" "$f"
done
rm "$t/driver" "$t/write"
rmdir "$t"
echo PASS_WRITE_RESTORE_PARTIAL
