set -eu

esp=/dev/block/by-name/esp
win=/dev/block/by-name/win
esp_mount=/data/local/tmp/elish-esp-repair
win_mount=/data/local/tmp/elish-win-efi-source

test "$(readlink -f "$esp")" = /dev/block/sda35
test "$(blockdev --getsize64 "$esp")" = 1073741824
test "$(readlink -f "$win")" = /dev/block/sda36
test "$(blockdev --getsize64 "$win")" = 70472675328
test ! -e "$esp_mount"
test ! -e "$win_mount"
mkdir "$esp_mount" "$win_mount"
esp_mounted=0
win_mounted=0
cleanup() {
    failed=0
    if [ "$esp_mounted" = 1 ]; then umount "$esp_mount" || failed=1; fi
    if [ "$win_mounted" = 1 ]; then umount "$win_mount" || failed=1; fi
    rmdir "$esp_mount" "$win_mount" || failed=1
    if [ "$failed" = 1 ]; then exit 1; fi
}
trap cleanup EXIT

/system_ext/bin/mount.ntfs -o ro,norecover "$win" "$win_mount"
win_mounted=1
grep " $win_mount fuseblk ro," /proc/mounts
source="$win_mount/Windows/Boot/EFI"

verify() {
    line=$(sha256sum "$1")
    test "${line%% *}" = "$2"
}

verify_sources() {
    verify "$source/boot.pnd.stl" 9881b4e8e3401bc0ced2dfa5bcf2858ade7669da3cd200e28e208bb97c889733
    verify "$source/SecureBootRecovery.efi" c83b8c6a81c77392e287dc693582af272fd157c5d01af8301b8fb440b3596b53
    verify "$source/kd_02_1d0f.dll" 135bde8e036a26bae5e6e57f0136e67833bbeb646b76f791d9693aef4a9b1c11
    verify "$source/kd_02_8086.dll" 4874f36cc1de10c5e69e5aeaefc43909d0b1bcf001c4fde8317fe3ff471f127a
    verify "$source/kd_07_1415.dll" 5c2732bcf7d92fd28ca5f3f89ff087a0e5ff32f8cf78b7b6d6b7169b5e58fcce
    verify "$source/kd_8003_5143.dll" 670dc19167a3f400677473c1ca560bafa649a450b77c89c20bfbe8d9ffaecac5
}

verify_sources
mount -t vfat -o rw "$esp" "$esp_mount"
esp_mounted=1
grep " $esp_mount vfat rw," /proc/mounts
target="$esp_mount/EFI/Microsoft/Boot"
test -f "$target/BCD"
test -s "$target/bootmgfw.efi"
for name in boot.pnd.stl SecureBootRecovery.efi kd_02_1d0f.dll kd_02_8086.dll kd_07_1415.dll kd_8003_5143.dll; do
    temporary="$target/.$name.elish-repair"
    test ! -e "$temporary"
    line=$(sha256sum "$source/$name")
    expected="${line%% *}"
    cp "$source/$name" "$temporary"
    verify "$temporary" "$expected"
    mv -f "$temporary" "$target/$name"
    verify "$target/$name" "$expected"
    echo "RESTORED $name $expected"
done
sync -f "$esp_mount"
