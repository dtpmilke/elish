import subprocess

adb = r'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe'

cmd = 'find /sys -name "*boot_reason*" -o -name "*reset_reason*" -o -name "*pon_reason*" 2>/dev/null'
res = subprocess.run([adb, '-s', 'ELISH_SERIAL', 'shell', '/debug_ramdisk/su', '-c', cmd], capture_output=True, text=True)
for line in res.stdout.splitlines():
    line = line.strip()
    if not line: continue
    val = subprocess.run([adb, '-s', 'ELISH_SERIAL', 'shell', '/debug_ramdisk/su', '-c', f'cat {line} 2>/dev/null'], capture_output=True, text=True).stdout.strip()
    if val:
        print(f'{line}: {val}')
