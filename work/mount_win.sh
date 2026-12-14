mkdir -p /mnt/win
mount -r -t ntfs /dev/block/sda36 /mnt/win || mount -r -t ntfs3 /dev/block/sda36 /mnt/win || mount -r /dev/block/sda36 /mnt/win
ls -la /mnt/win | grep -i hiber
