$Adb = 'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe'
$script = @'
echo "=== LOGDUMP ==="
strings -n 8 /dev/block/by-name/logdump 2>/dev/null | head -n 30
echo "=== OOPS ==="
strings -n 8 /dev/block/by-name/oops 2>/dev/null | head -n 30
'@
& $Adb shell "su -c '$script'"
