#!/system/bin/sh
# Выполняется на планшете под su: вернуть почищенный SYSTEM и BCD с bootsequence.
/system_ext/bin/mount.ntfs -o rw /dev/block/sda36 /data/local/tmp/winro
mount | grep -q "/data/local/tmp/esp" || mount -t vfat -o rw /dev/block/sda35 /data/local/tmp/esp
cp /data/local/tmp/winro/Windows/System32/config/SYSTEM /data/local/tmp/winro/Windows/System32/config/SYSTEM.pre-sofix3
cp /data/local/tmp/out/SYSTEM.v2 /data/local/tmp/winro/Windows/System32/config/SYSTEM
cp /data/local/tmp/esp/EFI/Microsoft/Boot/BCD /data/local/tmp/esp/EFI/Microsoft/Boot/BCD.pre-bootseq
cp /data/local/tmp/out/BCD /data/local/tmp/esp/EFI/Microsoft/Boot/BCD
sync
echo "== sha1 на устройстве:"
sha1sum /data/local/tmp/winro/Windows/System32/config/SYSTEM
sha1sum /data/local/tmp/esp/EFI/Microsoft/Boot/BCD
umount /data/local/tmp/winro
umount /data/local/tmp/esp
echo "== UNMOUNTED"
