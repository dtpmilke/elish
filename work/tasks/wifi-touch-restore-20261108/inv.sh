#!/system/bin/sh
# READ-ONLY inventory of the Windows volume (run on device).
W=/mnt/winro
echo "--- mount"
mount | grep -q "$W" || /system_ext/bin/mount.ntfs -o ro /dev/block/sda36 "$W" 2>&1 | tail -2
mount | grep winro
echo "--- oem inf: provider/class"
for f in $W/Windows/INF/oem*.inf; do
  p=$(grep -m1 -i '^ *Provider *=' "$f" | cut -d= -f2- | tr -d '\r')
  echo "$(basename $f) :: $p"
done
echo "--- inf matching touch keys"
grep -il -e NVTBB -e elishnt -e Novatek $W/Windows/INF/oem*.inf
echo "--- inf matching wlan keys"
grep -il -e qcwlan -e "VEN_17CB" -e QCOM_WLAN $W/Windows/INF/oem*.inf
echo "--- drivers of interest"
ls -l $W/Windows/System32/drivers/ | grep -iE "elish|qcgpio|qctree|qcwlan|qci2c|qcpep|qcspmi|nvtn|nt36" | awk '{print $5, $9}'
echo "--- elishnt service image path (from hive copy)"
echo "--- files in C:\\Windows\\System32\\DriverStore\\FileRepository matching elish/nvt"
ls -d $W/Windows/System32/DriverStore/FileRepository/*elish* 2>/dev/null
ls -d $W/Windows/System32/DriverStore/FileRepository/*nvt* 2>/dev/null
echo "--- setupapi tail timestamp"
ls -l $W/Windows/INF/setupapi.dev.log
echo DONE_INVENTORY
