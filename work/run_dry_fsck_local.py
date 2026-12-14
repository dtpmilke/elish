import subprocess

adb = r'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe'

script_content = """#!/system/bin/sh
umount -f /mnt/win 2>/dev/null || umount -l /mnt/win 2>/dev/null
/system_ext/bin/fsck.ntfs -n /dev/block/sda36
/system_ext/bin/mount.ntfs /dev/block/sda36 /mnt/win
mount | grep win
"""

with open("work/run_dry_fsck.sh", "w", newline="\n") as f:
    f.write(script_content)

subprocess.run([adb, "-s", "ELISH_SERIAL", "push", "work/run_dry_fsck.sh", "/data/local/tmp/run_dry_fsck.sh"], check=True)
subprocess.run([adb, "-s", "ELISH_SERIAL", "shell", "/debug_ramdisk/su", "-c", "chmod 755 /data/local/tmp/run_dry_fsck.sh"], check=True)
res = subprocess.run([adb, "-s", "ELISH_SERIAL", "shell", "/debug_ramdisk/su", "-c", "/data/local/tmp/run_dry_fsck.sh"], capture_output=True, text=True)
print("STDOUT:\n" + res.stdout)
print("STDERR:\n" + res.stderr)
