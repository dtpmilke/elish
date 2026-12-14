exec 2>&1
mkdir -p /mnt/win
mount -o rw /dev/block/sda36 /mnt/win || mount /dev/block/sda36 /mnt/win || mount -r -t ntfs /dev/block/sda36 /mnt/win || mount -r -t ntfs3 /dev/block/sda36 /mnt/win || mount -r /dev/block/sda36 /mnt/win
mount | grep win
ls -la /mnt/win/Windows/System32/Tasks/
