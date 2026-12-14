import subprocess

adb = r'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe'

cmd = """
sync
umount /mnt/win || true
/system_ext/bin/fsck.ntfs -n /dev/block/sda36
/system_ext/bin/mount.ntfs /dev/block/sda36 /mnt/win
mount | grep win
"""

res = subprocess.run([adb, '-s', 'ELISH_SERIAL', 'shell', '/debug_ramdisk/su', '-c', cmd], capture_output=True, text=True)
print("STDOUT:\n" + res.stdout)
print("STDERR:\n" + res.stderr)
