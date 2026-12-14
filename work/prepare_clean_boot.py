import subprocess

ADB = r"C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"

def run_cmd(cmd):
    p = subprocess.run([ADB, '-s', 'ELISH_SERIAL', 'shell', f"/debug_ramdisk/su -c '{cmd}'"], capture_output=True, text=True)
    if p.stdout.strip():
        print(p.stdout.strip())
    if p.stderr.strip():
        print("ERR:", p.stderr.strip())
    return p.returncode

print("=== 1. Checking fuser on /mnt/win ===")
run_cmd("fuser -m /mnt/win 2>/dev/null || true")

print("=== 2. Lazy unmount /mnt/win ===")
run_cmd("umount -l /mnt/win 2>/dev/null || true")
run_cmd("mount | grep sda36 || echo 'sda36 is now unmounted'")

print("=== 3. Running fsck.ntfs -d ===")
run_cmd("/system_ext/bin/fsck.ntfs -d /dev/block/sda36")

print("=== 4. Test mount rw to clean bootstat.dat ===")
run_cmd("mkdir -p /mnt/win && /system_ext/bin/mount.ntfs /dev/block/sda36 /mnt/win")
run_cmd("mount | grep win")
run_cmd("rm -f /mnt/win/Windows/bootstat.dat && echo 'bootstat.dat removed successfully'")
run_cmd("sync")
run_cmd("umount /mnt/win")
run_cmd("mount | grep sda36 || echo 'sda36 clean and unmounted!'")
