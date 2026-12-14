import subprocess

ADB = r"C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"

def run_cmd(cmd):
    p = subprocess.run([ADB, '-s', 'ELISH_SERIAL', 'shell', f"/debug_ramdisk/su -c '{cmd}'"], capture_output=True, text=True)
    if p.stdout.strip():
        print(p.stdout.strip())
    if p.stderr.strip():
        print("ERR:", p.stderr.strip())
    return p.returncode

print("Pushing SYSTEM_start3...")
subprocess.run([ADB, '-s', 'ELISH_SERIAL', 'push', r"C:\elish-pc\work\live_hives\SYSTEM_start3", "/data/local/tmp/SYSTEM_start3"])

run_cmd("umount -l /mnt/win 2>/dev/null || true")
run_cmd("/system_ext/bin/mount.ntfs /dev/block/sda36 /mnt/win")
run_cmd("mount | grep win")
run_cmd("cp -f /data/local/tmp/SYSTEM_start3 /mnt/win/Windows/System32/config/SYSTEM && echo COPIED_OK")
run_cmd("chmod 777 /mnt/win/Windows/System32/config/SYSTEM")
run_cmd("> /mnt/win/Windows/System32/config/SYSTEM.LOG1 && > /mnt/win/Windows/System32/config/SYSTEM.LOG2 && echo LOGS_CLEARED_OK")
run_cmd("rm -f /mnt/win/Windows/bootstat.dat && echo BOOTSTAT_REMOVED")
run_cmd("rm -f /data/local/tmp/SYSTEM_start3")
run_cmd("sync")
run_cmd("umount /mnt/win && echo UNMOUNT_OK")
run_cmd("/system_ext/bin/fsck.ntfs -d /dev/block/sda36")
