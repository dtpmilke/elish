#!/system/bin/sh
# Authorized ONLY BCD data replacement; no mount, reboot or FAT repair.
set -eu
cd /data/local/tmp/elish-bcd-deploy-20261108
OLD=858780c1e479629e4872d482d1e4e68f8704b77805ff33d9c00dc66f6bfe59bb
NEW=8ec5739217605e6a29024623265ee4eb3605f26e47fc31b24a908e85cb4468ad
file_sha256() { out=$(sha256sum "$1") || return 1; set -- $out; printf '%s\n' "$1"; }
check_identity() {
 test "$(id -u)" = 0
 test "$(getprop ro.product.device)" = elish
 test -b /dev/block/sda35
 grep -qx 'PARTNAME=esp' /sys/class/block/sda35/uevent
 test "$(blockdev --getsize64 /dev/block/sda35)" = 1073741824
 test "$(blockdev --getro /dev/block/sda35)" = 0
 major=$(cat /sys/class/block/sda35/dev)
 # Check root/su and Android init mount namespaces.
 awk -v dev="$major" '$3==dev {found=1} END {exit found ? 1 : 0}' /proc/self/mountinfo /proc/1/mountinfo
 test "$(cat /sys/class/power_supply/battery/capacity)" -ge 50
}
check_identity
# Exclusive one-shot marker is created before ANY partition write.
test ! -e write-v2-attempted
( set -C; : > write-v2-attempted )
test "$(wc -c < fixed.bcd | tr -d ' ')" = 32768
test "$(wc -c < original.bcd | tr -d ' ')" = 32768
test "$(file_sha256 fixed.bcd)" = 8ab37b34a5cff112f5b48b090d829c67486ff1da92a57b83c28f2623049d6c30
test "$(file_sha256 original.bcd)" = ef029b6e01c1c282bdbfc4ff52eda0f471731ffcb8450c75724577d7a2c4e460
test "$(file_sha256 /dev/block/sda35)" = "$OLD"
check_identity
rollback() {
 echo 'ROLLBACK_BEGIN'
 check_identity || { echo 'ROLLBACK_BLOCKED_IDENTITY'; exit 31; }
 dd if=original.bcd of=/dev/block/sda35 bs=4096 seek=1937 count=8 conv=notrunc,fsync || { echo 'ROLLBACK_WRITE_FAILED'; exit 32; }
 sync || exit 33
 restored=$(file_sha256 /dev/block/sda35) || exit 34
 echo "ROLLBACK_SHA256=$restored"
 test "$restored" = "$OLD" || exit 35
 echo 'ROLLBACK_EXACT_NO_REBOOT'
 exit 20
}
echo 'WRITE_BEGIN_BCD_32768_BYTES_ONLY'
if ! dd if=fixed.bcd of=/dev/block/sda35 bs=4096 seek=1937 count=8 conv=notrunc,fsync; then rollback; fi
if ! sync; then rollback; fi
if ! actual=$(file_sha256 /dev/block/sda35); then rollback; fi
echo "POST_SHA256=$actual"
if test "$actual" != "$NEW"; then rollback; fi
echo 'DEPLOY_OK_NO_REBOOT'
exit 0
