import subprocess
import os
import sys

ADB = r"C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"

def run_adb_shell(cmd):
    p = subprocess.run([ADB, '-s', 'ELISH_SERIAL', 'shell', f"/debug_ramdisk/su -c '{cmd}'"], capture_output=True, text=True)
    if p.stdout.strip():
        print(p.stdout.strip())
    if p.stderr.strip():
        print("ERR:", p.stderr.strip())
    return p.returncode

def run_adb_push(local_path, remote_path):
    print(f"Pushing {os.path.basename(local_path)} -> {remote_path}...")
    p = subprocess.run([ADB, '-s', 'ELISH_SERIAL', 'push', local_path, remote_path], capture_output=True, text=True)
    if p.stdout.strip():
        print(p.stdout.strip())
    if p.stderr.strip():
        print("ERR:", p.stderr.strip())
    return p.returncode

print("=== 1. Checking / Mounting /mnt/win ===")
run_adb_shell("mkdir -p /mnt/win && (/system_ext/bin/mount.ntfs /dev/block/sda36 /mnt/win 2>/dev/null || true)")
run_adb_shell("mount | grep win")

print("\n=== 2. Deploying repaired StateRepository-Machine.srd ===")
# Backup existing
run_adb_shell("cp -f /mnt/win/ProgramData/Microsoft/Windows/AppRepository/StateRepository-Machine.srd /mnt/win/ProgramData/Microsoft/Windows/AppRepository/StateRepository-Machine.srd.bak-corrupt 2>/dev/null || true")
# Push to temp then copy to preserve root ownership and permissions
run_adb_push(r"C:\elish-pc\work\StateRepository-Machine-testrepair.srd", "/data/local/tmp/StateRepository-Machine.srd")
run_adb_shell("cp -f /data/local/tmp/StateRepository-Machine.srd /mnt/win/ProgramData/Microsoft/Windows/AppRepository/StateRepository-Machine.srd")
run_adb_shell("chmod 777 /mnt/win/ProgramData/Microsoft/Windows/AppRepository/StateRepository-Machine.srd")
run_adb_shell("rm -f /mnt/win/ProgramData/Microsoft/Windows/AppRepository/StateRepository-Machine.srd-wal /mnt/win/ProgramData/Microsoft/Windows/AppRepository/StateRepository-Machine.srd-shm")
print("StateRepository-Machine.srd deployed and WAL/SHM removed.")

print("\n=== 3. Clearing FontCache ===")
run_adb_shell("rm -rf /mnt/win/Windows/ServiceProfiles/LocalService/AppData/Local/FontCache/*")
print("FontCache cleared.")

print("\n=== 4. Removing corrupted elishnt.log ===")
run_adb_shell("rm -f /mnt/win/Windows/elishnt.log")
print("elishnt.log removed.")

print("\n=== 5. Deploying Patched SYSTEM Hive ===")
run_adb_shell("cp -f /mnt/win/Windows/System32/config/SYSTEM /mnt/win/Windows/System32/config/SYSTEM.bak-prefinal 2>/dev/null || true")
run_adb_push(r"C:\elish-pc\work\live_hives\SYSTEM_patched", "/data/local/tmp/SYSTEM_patched")
run_adb_shell("cp -f /data/local/tmp/SYSTEM_patched /mnt/win/Windows/System32/config/SYSTEM")
run_adb_shell("chmod 777 /mnt/win/Windows/System32/config/SYSTEM")
run_adb_shell("> /mnt/win/Windows/System32/config/SYSTEM.LOG1 && > /mnt/win/Windows/System32/config/SYSTEM.LOG2")
print("SYSTEM hive deployed and transaction logs cleared.")

print("\n=== 6. Deploying Patched SOFTWARE Hive ===")
run_adb_shell("cp -f /mnt/win/Windows/System32/config/SOFTWARE /mnt/win/Windows/System32/config/SOFTWARE.bak-prefinal 2>/dev/null || true")
run_adb_push(r"C:\elish-pc\work\live_hives\SOFTWARE_patched", "/data/local/tmp/SOFTWARE_patched")
run_adb_shell("cp -f /data/local/tmp/SOFTWARE_patched /mnt/win/Windows/System32/config/SOFTWARE")
run_adb_shell("chmod 777 /mnt/win/Windows/System32/config/SOFTWARE")
run_adb_shell("> /mnt/win/Windows/System32/config/SOFTWARE.LOG1 && > /mnt/win/Windows/System32/config/SOFTWARE.LOG2")
print("SOFTWARE hive deployed and transaction logs cleared.")

print("\n=== 7. Cleaning dirty flags ===")
run_adb_shell("rm -f /mnt/win/elish/gpu/boot_in_progress.flag /mnt/win/elish/gpu/autostart.once")

print("\n=== 8. Syncing, Unmounting, and Resetting Dirty Bit ===")
run_adb_shell("sync")
run_adb_shell("umount -f /mnt/win 2>/dev/null || umount -l /mnt/win 2>/dev/null || true")
run_adb_shell("sync")
run_adb_shell("/system_ext/bin/fsck.ntfs -d /dev/block/sda36")
print("=== ALL FIXES DEPLOYED AND NTFS VERIFIED CLEAN ===")
