import subprocess

adb = r'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe'

def su_cmd(cmd):
    p = subprocess.run([adb, '-s', 'ELISH_SERIAL', 'shell', f"/debug_ramdisk/su -c '{cmd}'"], capture_output=True, text=True)
    return p.stdout.strip()

print("Pulling BCD from ESP...")
su_cmd("mount -t vfat /dev/block/sda35 /mnt/esp 2>/dev/null || true")
subprocess.run([adb, '-s', 'ELISH_SERIAL', 'pull', '/mnt/esp/EFI/Microsoft/Boot/BCD', r'C:\elish-pc\work\BCD_live_check'], capture_output=True, text=True)
print("Pulled BCD.")
