set -eu

device=/dev/block/by-name/esp
mountpoint=/data/local/tmp/elish-bcd-deploy
current_hash=e255105d60a4963216cfd32dc195098217eb7067fa86458157527f511ba96685
candidate_hash=2ff7c16e33b679a247b0fe11f382dc0b8be2eb0974927de18e33da49db1b806e

test "$(readlink -f "$device")" = /dev/block/sda35
test "$(blockdev --getsize64 "$device")" = 1073741824
test ! -e "$mountpoint"
if grep -E "^/dev/block/(by-name/esp|sda35) " /proc/mounts; then exit 1; fi
mkdir "$mountpoint"
if ! mount -t vfat -o rw "$device" "$mountpoint"; then
    rmdir "$mountpoint"
    exit 1
fi
committed=0
restore_needed=0
boot="$mountpoint/EFI/Microsoft/Boot"
rollback="$boot/elish-bcd-rollback-20261206"
staged="$boot/.elish-bcd-candidate"

check_hash() {
    line=$(sha256sum "$1")
    test "${line%% *}" = "$2"
}

cleanup() {
    status=$?
    trap - EXIT
    if [ "$committed" = 0 ] && [ "$restore_needed" = 1 ]; then
        cp "$rollback/BCD" "$staged" && mv -f "$staged" "$boot/BCD" || status=1
        for name in BCD.LOG BCD.LOG1 BCD.LOG2; do
            cp "$rollback/$name" "$boot/$name" || status=1
        done
        sync -f "$mountpoint" || status=1
    fi
    umount "$mountpoint" || status=1
    rmdir "$mountpoint" || status=1
    exit "$status"
}
trap cleanup EXIT

grep " $mountpoint vfat rw," /proc/mounts
check_hash "$boot/BCD" "$current_hash"
check_hash "$boot/BCD.LOG" 161a9d34eb51364a71107f309713191fbe57b68be27e4f87ae2a477689494fb8
for name in BCD.LOG1 BCD.LOG2; do
    check_hash "$boot/$name" e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
done
test ! -e "$rollback"
test ! -e "$staged"
base64 -d > "$staged"
check_hash "$staged" "$candidate_hash"

mkdir "$rollback"
for name in BCD BCD.LOG BCD.LOG1 BCD.LOG2; do
    cp "$boot/$name" "$rollback/$name"
    line=$(sha256sum "$boot/$name")
    check_hash "$rollback/$name" "${line%% *}"
done
sync -f "$mountpoint"
restore_needed=1
for name in BCD.LOG BCD.LOG1 BCD.LOG2; do
    mv "$boot/$name" "$rollback/$name.original"
done
mv -f "$staged" "$boot/BCD"
check_hash "$boot/BCD" "$candidate_hash"
sync -f "$mountpoint"
committed=1
echo "BCD_REPLACED $candidate_hash"
