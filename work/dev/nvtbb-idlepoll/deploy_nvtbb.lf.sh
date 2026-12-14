#!/system/bin/sh
set -eu

EXPECTED_OLD="1c779ea86046169193e2ed43f8908b6657502df2"
EXPECTED_NEW="e9754395c2266b5c6ab7b20b02292f88c936ef6b"
DRV_FILE="/mnt/win/Windows/System32/drivers/nvtbb.sys"
BAK_FILE="/mnt/win/Windows/System32/drivers/nvtbb.sys.prev.bak"
SRC_NEW="/data/local/tmp/nvtbb-idlepoll.signed.sys"

get_sha1() {
    set -- $(sha1sum "$1")
    echo "$1"
}

[ -f "$SRC_NEW" ] || { echo "ERROR: missing $SRC_NEW" >&2; exit 1; }
STAGE_SHA=$(get_sha1 "$SRC_NEW")
[ "$STAGE_SHA" = "$EXPECTED_NEW" ] || { echo "ERROR: staged SHA1 mismatch ($STAGE_SHA)" >&2; exit 1; }

if grep -q " /mnt/win " /proc/mounts; then umount /mnt/win; fi
/system_ext/bin/fsck.ntfs -d /dev/block/sda36
mkdir -p /mnt/win
/system_ext/bin/mount.ntfs /dev/block/sda36 /mnt/win

LIVE_SHA=$(get_sha1 "$DRV_FILE")
echo "Live nvtbb.sys SHA1: $LIVE_SHA"
[ "$LIVE_SHA" = "$EXPECTED_OLD" ] || { echo "ERROR: live SHA1 mismatch ($LIVE_SHA != $EXPECTED_OLD)" >&2; umount /mnt/win || true; exit 1; }

if [ ! -e "$BAK_FILE" ]; then cp "$DRV_FILE" "$BAK_FILE"; fi
BAK_SHA=$(get_sha1 "$BAK_FILE")
[ "$BAK_SHA" = "$EXPECTED_OLD" ] || { echo "ERROR: backup SHA1 mismatch" >&2; umount /mnt/win || true; exit 1; }

cat "$SRC_NEW" > "$DRV_FILE"
sync

WRITTEN_SHA=$(get_sha1 "$DRV_FILE")
if [ "$WRITTEN_SHA" != "$EXPECTED_NEW" ]; then
    cat "$BAK_FILE" > "$DRV_FILE"
    sync
    umount /mnt/win || true
    exit 1
fi

umount /mnt/win
/system_ext/bin/mount.ntfs -o ro /dev/block/sda36 /mnt/win
RO_SHA=$(get_sha1 "$DRV_FILE")
echo "RO-verified nvtbb.sys SHA1: $RO_SHA"
umount /mnt/win
[ "$RO_SHA" = "$EXPECTED_NEW" ] || { echo "ERROR: RO readback mismatch!" >&2; exit 1; }
rm -f "$SRC_NEW"
echo "DEPLOY_NVTBB_IDLEPOLL_OK"
