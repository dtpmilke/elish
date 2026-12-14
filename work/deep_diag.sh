echo "=== KERNEL CMDLINE ==="
cat /proc/cmdline
echo "=== MAGISK FILES ==="
ls -la /data/adb/
ls -la /data/adb/magisk/
echo "=== SDCARD ELISH ==="
ls -la /sdcard/elish/
echo "=== LOGFS / LAST KMSG ==="
ls -la /dev/logfs* /sys/fs/pstore/