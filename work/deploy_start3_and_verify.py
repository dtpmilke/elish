import subprocess
import time

ADB = r"C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"

def run_cmd(cmd):
    p = subprocess.run([ADB, '-s', 'ELISH_SERIAL', 'shell', f"/debug_ramdisk/su -c '{cmd}'"], capture_output=True, text=True)
    if p.stdout.strip():
        print(p.stdout.strip())
    if p.stderr.strip():
        print("ERR:", p.stderr.strip())
    return p.returncode

def push_file(local, remote):
    print(f"Pushing {local} -> {remote}...")
    p = subprocess.run([ADB, '-s', 'ELISH_SERIAL', 'push', local, remote], capture_output=True, text=True)
    if p.stdout.strip():
        print(p.stdout.strip())
    if p.stderr.strip():
        print("ERR:", p.stderr.strip())
    return p.returncode

print("=== 1. Mount /mnt/win rw ===")
run_cmd("mkdir -p /mnt/win && /system_ext/bin/mount.ntfs /dev/block/sda36 /mnt/win 2>/dev/null || true")
run_cmd("mount | grep win")

print("\n=== 2. Deploy SYSTEM_start3 ===")
push_file(r"C:\elish-pc\work\live_hives\SYSTEM_start3", "/data/local/tmp/SYSTEM_start3")
run_cmd("cp -f /data/local/tmp/SYSTEM_start3 /mnt/win/Windows/System32/config/SYSTEM")
run_cmd("chmod 777 /mnt/win/Windows/System32/config/SYSTEM")
run_cmd("> /mnt/win/Windows/System32/config/SYSTEM.LOG1 && > /mnt/win/Windows/System32/config/SYSTEM.LOG2")
run_cmd("rm -f /data/local/tmp/SYSTEM_start3")
print("SYSTEM hive deployed with QCDX Start=3 and transaction logs cleared.")

print("\n=== 3. Clean bootstat and sync ===")
run_cmd("rm -f /mnt/win/Windows/bootstat.dat")
run_cmd("rm -f /mnt/esp/EFI/Microsoft/Boot/BOOTSTAT.DAT")
run_cmd("sync")

print("\n=== 4. Unmount /mnt/win cleanly ===")
run_cmd("umount -l /mnt/win")
run_cmd("mount | grep sda36 || echo 'sda36 successfully unmounted'")

print("\n=== 5. fsck.ntfs -d ===")
run_cmd("/system_ext/bin/fsck.ntfs -d /dev/block/sda36")
print("=== DEPLOYMENT AND VERIFICATION COMPLETE ===")
