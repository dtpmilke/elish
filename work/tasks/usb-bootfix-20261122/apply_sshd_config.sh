#!/system/bin/sh
set -eu

if [ "$#" -ne 2 ]; then
    echo "Usage: $0 <expected_old_sha1> <expected_new_sha1>" >&2
    exit 1
fi

EXPECTED_OLD="$1"
EXPECTED_NEW="$2"
TARGET="/mnt/win/ProgramData/ssh/sshd_config"
BACKUP="/mnt/win/ProgramData/ssh/sshd_config.bak-20261122"
SRC_FIXED="/data/local/tmp/sshd_config.fixed"

get_sha1() {
    set -- $(sha1sum "$1")
    echo "$1"
}

check_not_mounted() {
    if grep -q " $1 " /proc/mounts; then
        echo "ERROR: $1 is still mounted!" >&2
        grep "$1" /proc/mounts >&2 || true
        exit 1
    fi
}

rollback_sshd() {
    echo "ROLLBACK: restoring sshd_config in-place from $BACKUP..." >&2
    if [ -f "$BACKUP" ]; then
        cat "$BACKUP" > "$TARGET" || true
        sync || true
    fi
}

echo "[1] Checking staged sshd_config.fixed..."
[ -f "$SRC_FIXED" ] || { echo "ERROR: missing $SRC_FIXED" >&2; exit 1; }
STAGE_SHA=$(get_sha1 "$SRC_FIXED")
echo "Staged SHA1: $STAGE_SHA"
[ "$STAGE_SHA" = "$EXPECTED_NEW" ] || { echo "ERROR: staged hash mismatch ($STAGE_SHA != $EXPECTED_NEW)" >&2; exit 1; }

echo "[2] Cleanly unmounting /mnt/win and /mnt/esp if mounted..."
if grep -q " /mnt/win " /proc/mounts; then
    umount /mnt/win
fi
if grep -q " /mnt/esp " /proc/mounts; then
    umount /mnt/esp
fi
check_not_mounted "/mnt/win"
check_not_mounted "/mnt/esp"

echo "[3] Running fsck.ntfs -d /dev/block/sda36..."
/system_ext/bin/fsck.ntfs -d /dev/block/sda36

echo "[4] Mounting /dev/block/sda36 rw on /mnt/win..."
mkdir -p /mnt/win
/system_ext/bin/mount.ntfs /dev/block/sda36 /mnt/win
MNT_LINE=$(grep " /mnt/win " /proc/mounts || true)
echo "Mount line: $MNT_LINE"
[ -n "$MNT_LINE" ] || { echo "ERROR: /mnt/win not mounted" >&2; exit 1; }
set -- $MNT_LINE
case "$4" in
    rw,*|*,rw,*|*,rw|rw) echo "Verified rw mount." ;;
    *) echo "ERROR: /mnt/win is NOT mounted rw ($4)!" >&2; umount /mnt/win || true; exit 1 ;;
esac

echo "[5] Verifying live sshd_config SHA1..."
LIVE_SHA=$(get_sha1 "$TARGET")
echo "Live sshd_config SHA1: $LIVE_SHA"
[ "$LIVE_SHA" = "$EXPECTED_OLD" ] || { echo "ERROR: live hash mismatch ($LIVE_SHA != $EXPECTED_OLD)" >&2; umount /mnt/win || true; exit 1; }

echo "[6] Creating on-device backup if missing..."
if [ ! -e "$BACKUP" ]; then
    cp "$TARGET" "$BACKUP"
fi
BAK_SHA=$(get_sha1 "$BACKUP")
[ "$BAK_SHA" = "$EXPECTED_OLD" ] || { echo "ERROR: backup verify failed ($BAK_SHA != $EXPECTED_OLD)" >&2; umount /mnt/win || true; exit 1; }

echo "[7] Overwriting sshd_config in-place to preserve NTFS ACLs..."
if ! (cat "$SRC_FIXED" > "$TARGET" && sync); then
    rollback_sshd
    umount /mnt/win || true
    exit 1
fi

echo "[8] Verifying written sshd_config before unmount..."
WRITTEN_SHA=$(get_sha1 "$TARGET")
echo "Written sshd_config SHA1: $WRITTEN_SHA"
if [ "$WRITTEN_SHA" != "$EXPECTED_NEW" ]; then
    echo "ERROR: post-write SHA1 mismatch ($WRITTEN_SHA != $EXPECTED_NEW)" >&2
    rollback_sshd
    umount /mnt/win || true
    exit 1
fi

echo "[9] Sync and clean unmount..."
sync
umount /mnt/win
check_not_mounted "/mnt/win"

echo "[10] Remounting ro for true disk read-back verification..."
/system_ext/bin/mount.ntfs -o ro /dev/block/sda36 /mnt/win
READBACK_SHA=$(get_sha1 "$TARGET")
echo "Read-back sshd_config SHA1: $READBACK_SHA"
if [ "$READBACK_SHA" != "$EXPECTED_NEW" ]; then
    echo "ERROR: read-back SHA1 mismatch ($READBACK_SHA != $EXPECTED_NEW)" >&2
    umount /mnt/win || true
    exit 1
fi

echo "[11] Clean final unmount and cleanup..."
umount /mnt/win
check_not_mounted "/mnt/win"
check_not_mounted "/mnt/esp"
rm -f "$SRC_FIXED"

echo "DEPLOY_SSHD_OK"
