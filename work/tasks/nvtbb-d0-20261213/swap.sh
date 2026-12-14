set -eu
umask 077
test "$(id -u)" = 0
test "$(getprop ro.serialno):$(getprop ro.product.device):$(getprop sys.boot_completed)" = ELISH_SERIAL:elish:1
grep -q '^tmpfs /dev tmpfs ' /proc/mounts
d=/dev/block/by-name/win
test "$(readlink -f "$d")" = /dev/block/sda36
test -b "$d"
if grep -E 'sda36 |by-name/win ' /proc/mounts; then exit 31; fi
t=$(mktemp -d /dev/elish-touch.XXXXXX)
m=$t/win
mkdir "$m"
f=$m/Windows/System32/drivers/nvtbb.sys
state=off
rollback=0
digest() { sha256sum "$1" | cut -d ' ' -f 1; }
write_sys() {
    dd if="$1" of="$f" bs=65536 conv=notrunc || return 1
    truncate -s "$(stat -c %s "$1")" "$f" || return 1
}
attach() {
    /system_ext/bin/mount.ntfs -o "$1,norecover" "$d" "$m" || return 1
    state=unknown
    grep " $m fuseblk $1," /proc/mounts || return 1
    test -f "$f" && test "$(readlink -f "$f")" = "$f" && test "$(stat -c %h "$f")" = 1 || return 1
    state=$1
}
detach() {
    if [ "$state" != off ]; then umount "$m" || return 1; state=off; fi
}
restore() {
    if [ "$state" != rw ]; then detach && attach rw || return 1; fi
    test "$(digest "$t/old")" = "$before" || return 1
    write_sys "$t/old" && sync && detach && attach ro && test "$(digest "$f")" = "$before" || return 1
    echo ROLLED_BACK
}
cleanup() {
    status=$?
    trap - EXIT HUP INT TERM
    if [ "$rollback" = 1 ]; then
        restore || { echo ROLLBACK_FAILED; status=45; }
    fi
    detach || exit 44
    if [ "$status" = 45 ]; then echo "KEEP=$t"; exit 45; fi
    rm -f "$t/new" "$t/old"
    rmdir "$m" "$t"
    echo UNMOUNTED
    exit "$status"
}
trap cleanup EXIT
trap 'exit 46' HUP INT TERM
before=__BEFORE__
after=__AFTER__
base64 -d > "$t/new" <<'PAYLOAD'
__DATA__
PAYLOAD
test "$(digest "$t/new")" = "$after"
command -v truncate
command -v dd
dd if="$t/new" of="$t/old" bs=65536 conv=notrunc
truncate -s 1 "$t/old"
test "$(stat -c %s "$t/old")" = 1
attach ro
test "$(digest "$f")" = "$before"
cat "$f" > "$t/old"
test "$(digest "$t/old")" = "$before"
echo "BEFORE=$before"
detach
attach rw
test "$(digest "$f")" = "$before"
rollback=1
write_sys "$t/new"
sync
test "$(digest "$f")" = "$after"
detach
attach ro
test "$(digest "$f")" = "$after"
rollback=0
echo "AFTER_REMOUNT=$after"
