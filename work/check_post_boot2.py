import subprocess

ADB = r"C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"

def run_cmd(cmd):
    p = subprocess.run([ADB, '-s', 'ELISH_SERIAL', 'shell', f"/debug_ramdisk/su -c '{cmd}'"], capture_output=True, text=True)
    if p.stdout.strip():
        print(p.stdout.strip())
    if p.stderr.strip():
        print("ERR:", p.stderr.strip())
    return p.returncode

run_cmd("mkdir -p /mnt/win && /system_ext/bin/mount.ntfs /dev/block/sda36 /mnt/win 2>&1")
run_cmd("ls -la /mnt/win/Windows/bootstat.dat")
run_cmd("ls -la /mnt/win/Windows/System32/config/SYSTEM.LOG1")
run_cmd("ls -la /mnt/win/Windows/System32/config/SOFTWARE.LOG1")
run_cmd("ls -la /mnt/win/Windows/MEMORY.DMP /mnt/win/Windows/Minidump")
