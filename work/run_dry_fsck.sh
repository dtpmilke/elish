#!/system/bin/sh
umount -f /mnt/win 2>/dev/null || umount -l /mnt/win 2>/dev/null
/system_ext/bin/fsck.ntfs -n /dev/block/sda36
/system_ext/bin/mount.ntfs /dev/block/sda36 /mnt/win
mount | grep win
