#!/system/bin/sh
# Снять SYSTEM + System.evtx после загрузки, которая завершилась самовыключением
fsck.ntfs -d /dev/block/sda36 2>&1 | tail -1
/system_ext/bin/mount.ntfs -o ro /dev/block/sda36 /data/local/tmp/winro
mkdir -p /data/local/tmp/out2
cp /data/local/tmp/winro/Windows/System32/config/SYSTEM /data/local/tmp/out2/SYSTEM.boot2
cp "/data/local/tmp/winro/Windows/System32/winevt/Logs/System.evtx" /data/local/tmp/out2/System2.evtx
# ntbtlog на случай включённого boot log + дамп автоchk если есть
ls /data/local/tmp/winro/Windows/ntbtlog.txt 2>/dev/null && cp /data/local/tmp/winro/Windows/ntbtlog.txt /data/local/tmp/out2/
ls /data/local/tmp/winro/Windows/System32/Logfiles/ChkDsk* 2>/dev/null
cp -r "/data/local/tmp/winro/Windows/System32/winevt/Logs/Microsoft-Windows-Kernel-Boot"* 2>/dev/null /data/local/tmp/out2/ 2>/dev/null
chmod 644 /data/local/tmp/out2/* 2>/dev/null
sha1sum /data/local/tmp/winro/Windows/System32/config/SYSTEM
umount /data/local/tmp/winro
echo "== DONE"
