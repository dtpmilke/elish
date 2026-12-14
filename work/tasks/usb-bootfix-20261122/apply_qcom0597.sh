#!/system/bin/sh
set -eu

EXPECTED_OLD="aab3f2703ebfb9e714f5544bfd03e0964bde8419"
EXPECTED_NEW="b64080fa3462fa26a7d2d8653b9c96fa2634f59f"
CFG_DIR="/mnt/win/Windows/System32/config"
SRC_PATCHED="/data/local/tmp/SYSTEM.patched"

get_sha1() {
    set -- $(sha1sum "$1")
    echo "$1"
}

check_not_mounted() {
    if grep -q " $1 " /proc/mounts; then
        echo "ERROR: $1 is still mounted!" >&2
        cat /proc/mounts | grep "$1" >&2 || true
        exit 1
    fi
}

rollback_hive() {
    echo "ROLLBACK: restoring SYSTEM from .bak-20261122..." >&2
    if [ -f "$CFG_DIR/SYSTEM.bak-20261122" ]; then
        cp "$CFG_DIR/SYSTEM.bak-20261122" "$CFG_DIR/SYSTEM" || true
        chmod 777 "$CFG_DIR/SYSTEM" || true
    fi
    if [ -f "$CFG_DIR/SYSTEM.LOG1.bak-20261122" ]; then
        cp "$CFG_DIR/SYSTEM.LOG1.bak-20261122" "$CFG_DIR/SYSTEM.LOG1" || true
    fi
    if [ -f "$CFG_DIR/SYSTEM.LOG2.bak-20261122" ]; then
        cp "$CFG_DIR/SYSTEM.LOG2.bak-20261122" "$CFG_DIR/SYSTEM.LOG2" || true
    fi
    sync || true
}

echo "[1] Checking staged patched hive..."
[ -f "$SRC_PATCHED" ] || { echo "ERROR: missing $SRC_PATCHED" >&2; exit 1; }
STAGE_SHA=$(get_sha1 "$SRC_PATCHED")
echo "Staged SHA1: $STAGE_SHA"
[ "$STAGE_SHA" = "$EXPECTED_NEW" ] || { echo "ERROR: staged hash mismatch" >&2; exit 1; }

echo "[2] Unmounting existing /mnt/win and /mnt/esp..."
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

echo "[5] Verifying live SYSTEM SHA1..."
LIVE_SHA=$(get_sha1 "$CFG_DIR/SYSTEM")
echo "Live SYSTEM SHA1: $LIVE_SHA"
[ "$LIVE_SHA" = "$EXPECTED_OLD" ] || { echo "ERROR: live SYSTEM hash mismatch ($LIVE_SHA != $EXPECTED_OLD)" >&2; umount /mnt/win || true; exit 1; }

echo "[6] Creating on-device backup..."
if [ ! -e "$CFG_DIR/SYSTEM.bak-20261122" ]; then
    cp "$CFG_DIR/SYSTEM" "$CFG_DIR/SYSTEM.bak-20261122"
fi
if [ -e "$CFG_DIR/SYSTEM.LOG1" ] && [ ! -e "$CFG_DIR/SYSTEM.LOG1.bak-20261122" ]; then
    cp "$CFG_DIR/SYSTEM.LOG1" "$CFG_DIR/SYSTEM.LOG1.bak-20261122"
fi
if [ -e "$CFG_DIR/SYSTEM.LOG2" ] && [ ! -e "$CFG_DIR/SYSTEM.LOG2.bak-20261122" ]; then
    cp "$CFG_DIR/SYSTEM.LOG2" "$CFG_DIR/SYSTEM.LOG2.bak-20261122"
fi
BAK_SHA=$(get_sha1 "$CFG_DIR/SYSTEM.bak-20261122")
[ "$BAK_SHA" = "$EXPECTED_OLD" ] || { echo "ERROR: backup verify failed ($BAK_SHA)" >&2; umount /mnt/win || true; exit 1; }

echo "[7] Writing patched SYSTEM and removing SYSTEM.LOG1/LOG2..."
if ! (cp "$SRC_PATCHED" "$CFG_DIR/SYSTEM" && chmod 777 "$CFG_DIR/SYSTEM" && rm -f "$CFG_DIR/SYSTEM.LOG1" "$CFG_DIR/SYSTEM.LOG2" && sync); then
    rollback_hive
    umount /mnt/win || true
    exit 1
fi

echo "[8] Verifying written SYSTEM and log removal before unmount..."
WRITTEN_SHA=$(get_sha1 "$CFG_DIR/SYSTEM")
echo "Written SYSTEM SHA1: $WRITTEN_SHA"
if [ "$WRITTEN_SHA" != "$EXPECTED_NEW" ] || [ -e "$CFG_DIR/SYSTEM.LOG1" ] || [ -e "$CFG_DIR/SYSTEM.LOG2" ]; then
    echo "ERROR: post-write verification failed!" >&2
    rollback_hive
    umount /mnt/win || true
    exit 1
fi

echo "[9] Sync and clean unmount..."
sync
umount /mnt/win
check_not_mounted "/mnt/win"

echo "[10] Remounting ro for disk read-back verification..."
/system_ext/bin/mount.ntfs -o ro /dev/block/sda36 /mnt/win
READBACK_SHA=$(get_sha1 "$CFG_DIR/SYSTEM")
echo "Read-back SYSTEM SHA1: $READBACK_SHA"
if [ "$READBACK_SHA" != "$EXPECTED_NEW" ] || [ -e "$CFG_DIR/SYSTEM.LOG1" ] || [ -e "$CFG_DIR/SYSTEM.LOG2" ]; then
    echo "ERROR: read-back verification failed!" >&2
    umount /mnt/win || true
    exit 1
fi

echo "[11] Clean final unmount and staging cleanup..."
umount /mnt/win
check_not_mounted "/mnt/win"
check_not_mounted "/mnt/esp"
rm -f "$SRC_PATCHED"

echo "DEPLOY_SYSTEM_OK"
