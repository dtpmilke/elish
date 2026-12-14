#!/system/bin/sh
set -e
mkdir -p /data/local/tmp/winmnt
umount /data/local/tmp/winmnt 2>/dev/null || true
fsck.ntfs -d /dev/block/sda36 || true
mount.ntfs -o rw /dev/block/sda36 /data/local/tmp/winmnt || mount -t ntfs -o rw /dev/block/sda36 /data/local/tmp/winmnt
ls -la /data/local/tmp/winmnt/Windows/System32/drivers/elishbl.sys
cp /data/local/tmp/elishbl-bl3.sys /data/local/tmp/winmnt/Windows/System32/drivers/elishbl.sys
sha1sum /data/local/tmp/winmnt/Windows/System32/drivers/elishbl.sys
sync
umount /data/local/tmp/winmnt
echo FIX_OK
