import time, subprocess

print("Waiting for recovery mode...")
for i in range(15):
    res = subprocess.run(["adb", "devices"], capture_output=True, text=True)
    if "recovery" in res.stdout:
        print("Device in recovery!")
        break
    time.sleep(2)

cmd = (
    "mkdir -p /mnt/win && "
    "/system/bin/mount.ntfs -o ro /dev/block/sda36 /mnt/win && "
    "ls -la /mnt/win/Windows/Minidump /mnt/win/Windows/MEMORY.DMP /mnt/win/DumpStack*"
)
m_res = subprocess.run(["adb", "-s", "ELISH_SERIAL", "shell", cmd], capture_output=True, text=True)
print("STDOUT:\n", m_res.stdout)
print("STDERR:\n", m_res.stderr)
