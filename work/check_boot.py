import time, subprocess

for i in range(12):
    time.sleep(5)
    # Ping
    ping_res = subprocess.run(["ping", "-n", "1", "-w", "1000", "192.0.2.1"], capture_output=True, text=True)
    ping_ok = "TTL=" in ping_res.stdout or "Reply from 192.0.2.1" in ping_res.stdout
    
    # ADB
    adb_res = subprocess.run(["adb", "devices"], capture_output=True, text=True)
    adb_out = [line for line in adb_res.stdout.splitlines() if line and not line.startswith("*") and not line.startswith("List")]
    
    # Fastboot
    fb_res = subprocess.run(["fastboot", "devices"], capture_output=True, text=True)
    fb_out = [line for line in fb_res.stdout.splitlines() if line]
    
    print(f"[{i*5}s] Ping: {ping_ok} | ADB: {adb_out} | FB: {fb_out}")
    if ping_ok:
        print("WINDOWS BOOTED! Ping responded!")
        break
    if adb_out or fb_out:
        print("Device in Android/Recovery/Fastboot! Crash/Reboot detected!")
        break
