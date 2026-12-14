import subprocess

adb = r'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe'

def su_cmd(cmd):
    p = subprocess.run([adb, '-s', 'ELISH_SERIAL', 'shell', f"/debug_ramdisk/su -c '{cmd}'"], capture_output=True, text=True)
    return p.stdout.strip()

print("Checking logfs / dev/block/bootdevice/by-name/logfs...")
su_cmd("mkdir -p /mnt/logfs && mount -t vfat /dev/block/bootdevice/by-name/logfs /mnt/logfs 2>/dev/null || true")
print("logfs files:", su_cmd("ls -la /mnt/logfs/ 2>/dev/null"))
print("logfs tail of latest:")
print(su_cmd("cat /mnt/logfs/UefiLog_0.txt 2>/dev/null | tail -n 25 || cat /mnt/logfs/UefiLog.txt 2>/dev/null | tail -n 25"))
