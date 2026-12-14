#!/system/bin/sh
# READ-ONLY: locate nvtbb INF and confirm the nvtbb service record.
W=/mnt/winro
mount | grep -q "$W" || /system_ext/bin/mount.ntfs -o ro /dev/block/sda36 "$W" 2>&1 | tail -1
echo "--- find nvtbb inf (depth 4)"
find $W -maxdepth 4 -iname 'nvtbb*.inf' 2>/dev/null
echo "--- Windows\\INF nvt*"
ls -l $W/Windows/INF/nvt* 2>/dev/null
echo "--- DriverStore nvt*"
ls -d $W/Windows/System32/DriverStore/FileRepository/*nvt* 2>/dev/null
echo "--- root of C: dirs (top 25, name only)"
ls -1 $W | head -25
echo DONE_NVTINF
