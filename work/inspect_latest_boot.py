import subprocess

adb = r'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe'

def su_cmd(cmd):
    p = subprocess.run([adb, '-s', 'ELISH_SERIAL', 'shell', f"/debug_ramdisk/su -c '{cmd}'"], capture_output=True, text=True)
    return p.stdout.strip()

print("Mounting...")
su_cmd("mkdir -p /mnt/win /mnt/esp")
su_cmd("/system_ext/bin/mount.ntfs /dev/block/sda36 /mnt/win 2>/dev/null || true")
su_cmd("mount -t vfat /dev/block/sda35 /mnt/esp 2>/dev/null || true")

print("Mounts:")
print(su_cmd("mount | grep -E 'win|esp'"))

print("\nMinidump:")
print(su_cmd("ls -la /mnt/win/Windows/Minidump/ 2>/dev/null"))

print("\nMemory dump:")
print(su_cmd("ls -la /mnt/win/Windows/MEMORY.DMP 2>/dev/null"))

print("\nSystem.evtx:")
print(su_cmd("ls -la /mnt/win/Windows/System32/winevt/Logs/System.evtx 2>/dev/null"))

print("\nApplication.evtx:")
print(su_cmd("ls -la /mnt/win/Windows/System32/winevt/Logs/Application.evtx 2>/dev/null"))

print("\nESP UEFI Logs:")
print(su_cmd("ls -la /mnt/esp/ 2>/dev/null"))
