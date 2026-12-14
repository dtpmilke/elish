#!/bin/sh
set -eu
IMAGE=/mnt/c/elish-pc/work/tasks/esp-readback-20261108/esp-sda35.img
EXPECTED=858780c1e479629e4872d482d1e4e68f8704b77805ff33d9c00dc66f6bfe59bb
FSCK=$(command -v fsck.fat || command -v dosfsck || true)
if [ -z "$FSCK" ] && [ -x /mnt/c/elish-pc/work/tasks/esp-fat-check-20261108/tools/extracted/usr/sbin/fsck.fat ]; then
    FSCK=/mnt/c/elish-pc/work/tasks/esp-fat-check-20261108/tools/extracted/usr/sbin/fsck.fat
fi
[ -n "$FSCK" ] || { printf 'BLOCKED: fsck.fat not installed\n'; exit 20; }
BEFORE=$(sha256sum "$IMAGE")
[ "${BEFORE%% *}" = "$EXPECTED" ] || { printf 'HASH MISMATCH\n'; exit 21; }
printf 'HASH_BEFORE %s\n' "$BEFORE"
printf 'CHECKER %s\n' "$FSCK"
set +e
"$FSCK" -n -v "$IMAGE"
RESULT=$?
set -e
AFTER=$(sha256sum "$IMAGE")
printf 'FSCK_EXIT %s\nHASH_AFTER %s\n' "$RESULT" "$AFTER"
[ "$BEFORE" = "$AFTER" ] || { printf 'IMAGE CHANGED\n'; exit 22; }
printf 'IMAGE_UNCHANGED\n'
exit "$RESULT"
