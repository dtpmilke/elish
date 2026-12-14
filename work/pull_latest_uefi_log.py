import subprocess
import os

ADB = r"C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"

def run_cmd(cmd):
    p = subprocess.run([ADB, '-s', 'ELISH_SERIAL', 'shell', f"/debug_ramdisk/su -c '{cmd}'"], capture_output=True, text=True)
    if p.stdout.strip():
        print(p.stdout.strip())
    if p.stderr.strip():
        print("ERR:", p.stderr.strip())
    return p.returncode

run_cmd("mkdir -p /mnt/logfs && mount /dev/block/bootdevice/by-name/logfs /mnt/logfs 2>/dev/null || true")
run_cmd("ls -la /mnt/logfs")
run_cmd("cp /mnt/logfs/UefiLog*.txt /data/local/tmp/")

os.makedirs("work/uefi_logs_latest", exist_ok=True)
for i in range(5):
    subprocess.run([ADB, '-s', 'ELISH_SERIAL', 'pull', f"/data/local/tmp/UefiLog{i}.txt", f"work/uefi_logs_latest/UefiLog{i}.txt"], capture_output=True)

for i in range(5):
    f = f"work/uefi_logs_latest/UefiLog{i}.txt"
    if os.path.exists(f) and os.path.getsize(f) > 0:
        data = open(f, 'rb').read().replace(b'\x00', b'').decode('utf-8', errors='ignore')
        lines = [line.strip() for line in data.splitlines() if line.strip()]
        print(f"\n--- {f} (size={os.path.getsize(f)}, lines={len(lines)}) ---")
        for l in lines[-15:]:
            print(" ", l)
