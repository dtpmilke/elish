import subprocess

ADB = r"C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"

def cmd(c):
    res = subprocess.run([ADB, "-s", "ELISH_SERIAL", "shell", f"su -c '{c}'"], capture_output=True, text=True, timeout=10)
    print("OUT:", res.stdout.strip())
    print("ERR:", res.stderr.strip())

print("Unmounting...")
cmd("umount -l /mnt/win; umount -l /mnt/esp")
print("Remounting...")
cmd("mkdir -p /mnt/esp /mnt/win; mount -t vfat -o ro /dev/block/sda35 /mnt/esp; mount -t ntfs-3g /dev/block/sda36 /mnt/win || mount -t ntfs3 /dev/block/sda36 /mnt/win || mount -t ntfs /dev/block/sda36 /mnt/win")
print("Testing ls /mnt/win...")
cmd("ls /mnt/win | head -n 5")
