$Adb = 'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe'
$cmd = 'mount | grep -E "sda3[56]|/mnt/win"'
& $Adb -s ELISH_SERIAL shell "/debug_ramdisk/su -c '$cmd'"
