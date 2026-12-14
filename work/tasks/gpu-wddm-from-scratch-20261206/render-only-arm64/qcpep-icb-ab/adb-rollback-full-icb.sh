
set -eu
umask 077
test "$(id -u)" = 0
grep -q '^tmpfs /dev tmpfs ' /proc/mounts
d=/dev/block/by-name/win
test "$(readlink -f "$d")" = /dev/block/sda36
test -b "$d"
if grep -E '^(/dev/block/(by-name/win|sda36)) ' /proc/mounts; then exit 31; fi
test -x /system_ext/bin/mount.ntfs
t=$(mktemp -d /dev/elish-qcpep.XXXXXX)
m=$t/windows
b=$t/baseline.sys
mkdir "$m"
mounted=0
cleanup() {
    if [ "$mounted" -eq 1 ]; then umount "$m" || return 42; fi
    if [ -f "$b" ]; then rm "$b" || return 43; fi
    rmdir "$m" "$t"
}
trap 'status=$?; trap - EXIT; cleanup || exit 44; exit "$status"' EXIT
base64 -d > "$b" <<'QCPEP_BASE64_PAYLOAD'
__QCPEP_PAYLOAD__QCPEP_BASE64_PAYLOAD
base=167ca99636e9a955d2249e423009c1787026bdb756ebd1bd289ea3041a06d648
testhash=1efb8e22ba9c9f6e360868a6662062668b8663d987b012645b0d843a27e48a13
digest_file() { sha256sum "$1" | cut -d ' ' -f 1; }
test "$(digest_file "$b")" = "$base"
echo BASELINE_STAGED
file="$m/Windows/System32/DriverStore/FileRepository/qcpep.wd8250.inf_arm64_5946bbfc6d49db89/qcpep8250.sys"
mount_ntfs() {
    /system_ext/bin/mount.ntfs -o "$1,norecover" "$d" "$m"
    mounted=1
    grep " $m fuseblk $1," /proc/mounts
}
mount_ntfs ro
test -f "$file"
test "$(readlink -f "$file")" = "$file"
test "$(stat -c %s "$file")" = "$(stat -c %s "$b")"
before=$(digest_file "$file")
echo "BEFORE_SHA256=$before"
test "$before" = "$testhash" || test "$before" = "$base"
umount "$m"
mounted=0
if [ "$before" = "$testhash" ]; then
    mount_ntfs rw
    test "$(digest_file "$file")" = "$testhash"
    if ! dd if="$b" of="$file" bs=65536 conv=notrunc || [ "$(digest_file "$file")" != "$base" ]; then
        echo 'First write failed; retrying the verified baseline once' >&2
        dd if="$b" of="$file" bs=65536 conv=notrunc
        test "$(digest_file "$file")" = "$base"
    fi
    sync
    umount "$m"
    mounted=0
fi
mount_ntfs ro
after=$(digest_file "$file")
test "$after" = "$base"
umount "$m"
mounted=0
echo "AFTER_REMOUNT_SHA256=$after"
