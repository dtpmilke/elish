#!/system/bin/sh
set -eu

EXPECTED_OLD="330626a2de9f96c7c490f1ba069e1c684ff1b189"
EXPECTED_NEW="c118d21156ccf07ca6457322159077b7f7f56075"
DRV_DIR="/mnt/win/Windows/System32/DriverStore/FileRepository/qcsmmu8250.inf_arm64_326da5121bfa3145"
DRV_FILE="$DRV_DIR/qcsmmu8250.sys"
BAK_FILE="$DRV_DIR/qcsmmu8250.sys.xblfix.bak"
SRC_NEW="/data/local/tmp/qcsmmu8250-hupcf.signed.sys"

get_sha1() {
    set -- $(sha1sum "$1")
    echo "$1"
}

echo "[1] Checking staged qcsmmu8250-hupcf..."
[ -f "$SRC_NEW" ] || { echo "ERROR: missing $SRC_NEW" >&2; exit 1; }
STAGE_SHA=$(get_sha1 "$SRC_NEW")
echo "Staged SHA1: $STAGE_SHA"
[ "$STAGE_SHA" = "$EXPECTED_NEW" ] || { echo "ERROR: staged SHA1 mismatch!" >&2; exit 1; }

echo "[2] Unmounting /mnt/win if mounted..."
if grep -q " /mnt/win " /proc/mounts; then
    umount /mnt/win
fi

echo "[3] Running fsck.ntfs -d /dev/block/sda36..."
/system_ext/bin/fsck.ntfs -d /dev/block/sda36

echo "[4] Mounting /dev/block/sda36 rw on /mnt/win..."
mkdir -p /mnt/win
/system_ext/bin/mount.ntfs /dev/block/sda36 /mnt/win
MNT_LINE=$(grep " /mnt/win " /proc/mounts || true)
echo "Mount: $MNT_LINE"
[ -n "$MNT_LINE" ] || { echo "ERROR: not mounted" >&2; exit 1; }

echo "[5] Verifying live qcsmmu8250.sys SHA1 (xblfix)..."
[ -f "$DRV_FILE" ] || { echo "ERROR: missing $DRV_FILE" >&2; umount /mnt/win || true; exit 1; }
LIVE_SHA=$(get_sha1 "$DRV_FILE")
echo "Live SHA1: $LIVE_SHA"
[ "$LIVE_SHA" = "$EXPECTED_OLD" ] || { echo "ERROR: live SHA1 mismatch ($LIVE_SHA != $EXPECTED_OLD)" >&2; umount /mnt/win || true; exit 1; }

echo "[6] Creating on-device backup $BAK_FILE..."
if [ ! -e "$BAK_FILE" ]; then
    cp "$DRV_FILE" "$BAK_FILE"
fi
BAK_SHA=$(get_sha1 "$BAK_FILE")
echo "Backup SHA1: $BAK_SHA"
[ "$BAK_SHA" = "$EXPECTED_OLD" ] || { echo "ERROR: backup SHA1 mismatch" >&2; umount /mnt/win || true; exit 1; }

echo "[7] Writing qcsmmu8250-hupcf in-place (preserving NTFS ACLs)..."
cat "$SRC_NEW" > "$DRV_FILE"
sync

WRITTEN_SHA=$(get_sha1 "$DRV_FILE")
echo "Written SHA1: $WRITTEN_SHA"
if [ "$WRITTEN_SHA" != "$EXPECTED_NEW" ]; then
    echo "ERROR: post-write SHA1 mismatch! Rolling back..." >&2
    cat "$BAK_FILE" > "$DRV_FILE"
    sync
    umount /mnt/win || true
    exit 1
fi

echo "[8] Unmounting and verifying via clean ro remount..."
umount /mnt/win
/system_ext/bin/mount.ntfs -o ro /dev/block/sda36 /mnt/win
RO_SHA=$(get_sha1 "$DRV_FILE")
echo "RO-verified SHA1: $RO_SHA"
umount /mnt/win

[ "$RO_SHA" = "$EXPECTED_NEW" ] || { echo "ERROR: RO readback mismatch!" >&2; exit 1; }
rm -f "$SRC_NEW"
echo "DEPLOY_SMMU_HUPCF_OK"
