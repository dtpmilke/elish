import subprocess

adb = r'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe'

cmd = "dmesg | grep -E -i 'reset|pon|reason|reboot' | head -n 30"
res = subprocess.run([adb, '-s', 'ELISH_SERIAL', 'shell', '/debug_ramdisk/su', '-c', cmd], capture_output=True, text=True)
print(res.stdout)
