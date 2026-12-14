mkdir -p /mnt/esp
mount -t vfat /dev/block/sda35 /mnt/esp
ls -la /mnt/esp/EFI/Microsoft/Boot/
