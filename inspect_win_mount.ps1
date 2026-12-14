$Adb = 'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe'

$cmd = @'
mkdir -p /mnt/esp /mnt/win
mount -t vfat -o ro /dev/block/sda35 /mnt/esp 2>&1
echo "=== ESP MOUNT RC=$? ==="
ls -la /mnt/esp/
ls -la /mnt/esp/EFI/
ls -la /mnt/esp/EFI/Boot/ 2>/dev/null
ls -la /mnt/esp/EFI/Microsoft/Boot/ 2>/dev/null

mount -t ntfs3 -o ro /dev/block/sda36 /mnt/win 2>&1 || mount -t ntfs -o ro /dev/block/sda36 /mnt/win 2>&1
echo "=== WIN MOUNT RC=$? ==="
ls -la /mnt/win/ 2>/dev/null | head -n 20
ls -la /mnt/win/Windows/Minidump/ 2>/dev/null
ls -la /mnt/win/Windows/MEMORY.DMP 2>/dev/null
'@

& $Adb shell "su -c '$cmd'"
