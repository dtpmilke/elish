import subprocess

adb = r'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe'

cmd = """
mkdir -p /mnt/esp
mount -o ro -t vfat /dev/block/sda35 /mnt/esp 2>/dev/null || mount -t vfat /dev/block/sda35 /mnt/esp
ls -la /mnt/esp/EFI/Microsoft/Boot/
"""

subprocess.run([adb, "-s", "ELISH_SERIAL", "shell", "/debug_ramdisk/su", "-c", "sh -c '" + cmd.replace('\n', ';') + "'"], check=True)
