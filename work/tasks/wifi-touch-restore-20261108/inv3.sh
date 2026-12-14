#!/system/bin/sh
# READ-ONLY: verify DriverStore packages referenced by the demoted services actually exist.
W=/mnt/winro
FR=$W/Windows/System32/DriverStore/FileRepository
echo "--- mount"
mount | grep -q "$W" || /system_ext/bin/mount.ntfs -o ro /dev/block/sda36 "$W" 2>&1 | tail -1
mount | grep winro
echo "--- qcgpio_i pkg"
ls -l "$FR/qcgpio_i.inf_arm64_cd96c96c6f83e617/" 2>&1 | head -10
echo "--- FileRepository gpio/tree packages"
ls -d "$FR"/*qcgpio* "$FR"/*qctree* "$FR"/*QcTrEE* "$FR"/*qcwlan* "$FR"/*qcpep* "$FR"/*nvt* 2>&1
echo "--- System32\\drivers (all elish/qc/nvt, full names)"
ls -1 $W/Windows/System32/drivers/ | grep -iE "elish|qcgpio|qctree|qcwlan|qci2c|qcpep|qcspmi|nvtbb|qcom" 
echo "--- INF dir listing (oem only, first 30)"
ls -1 $W/Windows/INF/oem*.inf 2>/dev/null | head -30
echo DONE_SVCINV
