#!/system/bin/sh
set -eu

if [ "$#" -ne 2 ]; then
    echo "Usage: $0 <expected_old_sha1> <expected_new_sha1>" >&2
    exit 1
fi

EXPECTED_OLD="$1"
EXPECTED_NEW="$2"
CFG_DIR="/mnt/win/Windows/System32/config"
SRC_PATCHED="/data/local/tmp/SYSTEM.step3b"

get_sha1() {
    set -- $(sha1sum "$1")
    echo "$1"
}

check_not_mounted() {
    if grep -q " $1 " /proc/mounts; then
        echo "ERROR: $1 is still mounted!" >&2
        exit 1
    fi
}

echo "[1] Checking staged SYSTEM.step3b..."
STAGE_SHA=$(get_sha1 "$SRC_PATCHED")
echo "Staged SHA1: $STAGE_SHA"
[ "$STAGE_SHA" = "$EXPECTED_NEW" ] || { echo "ERROR: staged hash mismatch" >&2; exit 1; }

echo "[2] Unmounting /mnt/win and /mnt/esp if mounted..."
grep -q " /mnt/win " /proc/mounts && umount /mnt/win
grep -q " /mnt/esp " /proc/mounts && umount /mnt/esp
check_not_mounted "/mnt/win"
check_not_mounted "/mnt/esp"

echo "[3] Running fsck.ntfs -d /dev/block/sda36..."
/system_ext/bin/fsck.ntfs -d /dev/block/sda36

echo "[4] Mounting /dev/block/sda36 rw on /mnt/win..."
mkdir -p /mnt/win
/system_ext/bin/mount.ntfs /dev/block/sda36 /mnt/win
MNT_LINE=$(grep " /mnt/win " /proc/mounts || true)
set -- $MNT_LINE
case "$4" in
    rw,*|*,rw,*|*,rw|rw) echo "Verified rw mount." ;;
    *) echo "ERROR: /mnt/win not rw ($4)" >&2; umount /mnt/win || true; exit 1 ;;
esac

echo "[5] Verifying live SYSTEM SHA1..."
LIVE_SHA=$(get_sha1 "$CFG_DIR/SYSTEM")
echo "Live SYSTEM SHA1: $LIVE_SHA"
[ "$LIVE_SHA" = "$EXPECTED_OLD" ] || { echo "ERROR: live hash mismatch ($LIVE_SHA)" >&2; umount /mnt/win || true; exit 1; }

echo "[6] Backup & write SYSTEM.step3b + clear LOG1/LOG2..."
[ -e "$CFG_DIR/SYSTEM.bak-step3b-20261122" ] || cp "$CFG_DIR/SYSTEM" "$CFG_DIR/SYSTEM.bak-step3b-20261122"
cp "$SRC_PATCHED" "$CFG_DIR/SYSTEM"
chmod 777 "$CFG_DIR/SYSTEM"
rm -f "$CFG_DIR/SYSTEM.LOG1" "$CFG_DIR/SYSTEM.LOG2"
sync

WRITTEN_SHA=$(get_sha1 "$CFG_DIR/SYSTEM")
echo "Written SHA1: $WRITTEN_SHA"
[ "$WRITTEN_SHA" = "$EXPECTED_NEW" ] || { echo "ERROR: post-write mismatch" >&2; umount /mnt/win || true; exit 1; }

echo "[7] Clean unmount + ro read-back..."
sync
umount /mnt/win
check_not_mounted "/mnt/win"
/system_ext/bin/mount.ntfs -o ro /dev/block/sda36 /mnt/win
RB_SHA=$(get_sha1 "$CFG_DIR/SYSTEM")
echo "Read-back SHA1: $RB_SHA"
[ "$RB_SHA" = "$EXPECTED_NEW" ] || { echo "ERROR: read-back mismatch" >&2; umount /mnt/win || true; exit 1; }

umount /mnt/win
check_not_mounted "/mnt/win"
check_not_mounted "/mnt/esp"
rm -f "$SRC_PATCHED"
echo "DEPLOY_STEP3B_OK"
