$Adb = 'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe'
$script = @'
echo "=== DMESG RESET REASON ==="
dmesg | grep -iE 'warm|cold|reset|reboot|panic|watchdog|boot_after|restart_reason' | head -n 30
echo "=== CMDLINE ==="
cat /proc/cmdline
echo "=== BOOT TIME ==="
uptime
'@
& $Adb shell "su -c '$script'"
