import time, subprocess, sys

adb_cmd = ["adb", "-s", "ELISH_SERIAL"]
fb_cmd = ["fastboot", "-s", "ELISH_SERIAL"]
boot_img = r"C:\elish-pc\data\xe\elish-gpu\next\img\Mu-elish-dcvs1-pep12c-soid3.img"

print("1. Rebooting to recovery...")
subprocess.run(adb_cmd + ["reboot", "recovery"])

print("2. Waiting for recovery mode...")
for _ in range(20):
    res = subprocess.run(["adb", "devices"], capture_output=True, text=True)
    if "recovery" in res.stdout:
        print("Device in recovery!")
        break
    time.sleep(2)
else:
    print("Failed to reach recovery mode!")
    sys.exit(1)

print("3. Clearing dirty flag with fsck.ntfs...")
res = subprocess.run(adb_cmd + ["shell", "/system/bin/fsck.ntfs -d /dev/block/sda36"], capture_output=True, text=True)
print("fsck output:\n", res.stdout)

print("4. Rebooting to bootloader...")
subprocess.run(adb_cmd + ["reboot", "bootloader"])

print("5. Waiting for fastboot...")
for _ in range(15):
    res = subprocess.run(["fastboot", "devices"], capture_output=True, text=True)
    if "fastboot" in res.stdout:
        print("Device in fastboot!")
        break
    time.sleep(2)
else:
    print("Failed to reach fastboot!")
    sys.exit(1)

print(f"6. Booting proven image: {boot_img}...")
res = subprocess.run(fb_cmd + ["boot", boot_img], capture_output=True, text=True)
print("Boot stdout:\n", res.stdout)
print("Boot stderr:\n", res.stderr)
