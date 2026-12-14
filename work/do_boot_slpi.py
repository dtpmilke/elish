import subprocess
import time
import sys
import os

ADB = r"C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"
FB = r"C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\fastboot.exe"
IMG = r"C:\elish-pc\data\xe\elish-gpu\next\img\Mu-elish-slpi.img"
SSH_EXE = r"C:\Program Files\Git\usr\bin\ssh.exe"
KEY = r"C:\elish-pc\secrets\elish_ed25519"

def check_adb():
    try:
        res = subprocess.run([ADB, "devices"], capture_output=True, text=True, timeout=5)
        for line in res.stdout.splitlines():
            if "ELISH_SERIAL" in line:
                return True
    except Exception:
        pass
    return False

def check_fastboot():
    try:
        res = subprocess.run([FB, "devices"], capture_output=True, text=True, timeout=5)
        for line in res.stdout.splitlines():
            if "ELISH_SERIAL" in line:
                return True
    except Exception:
        pass
    return False

def check_ssh(ip):
    try:
        res = subprocess.run([
            SSH_EXE,
            "-i", KEY,
            "-o", "StrictHostKeyChecking=no",
            "-o", "ConnectTimeout=3",
            "-o", "BatchMode=yes",
            f"user@{ip}",
            "whoami"
        ], capture_output=True, text=True, timeout=5)
        if res.returncode == 0 and "user" in res.stdout:
            return True
    except Exception:
        pass
    return False

def main():
    print(f"=== Starting Boot Process for {IMG} ===")
    assert os.path.exists(IMG), f"Missing {IMG}"
    assert os.path.exists(FB), f"Missing {FB}"
    assert os.path.exists(ADB), f"Missing {ADB}"

    # Check if already in fastboot or adb
    if check_fastboot():
        print("Device ELISH_SERIAL is already in Fastboot!")
    elif check_adb():
        print("Device ELISH_SERIAL detected in ADB mode. Rebooting to bootloader...")
        subprocess.run([ADB, "-s", "ELISH_SERIAL", "reboot", "bootloader"], check=True)
        time.sleep(5)
    else:
        print("Device not seen in ADB or Fastboot yet, waiting...")

    # Wait for Fastboot
    fb_found = False
    for i in range(20):
        if check_fastboot():
            fb_found = True
            print(f"Fastboot device ELISH_SERIAL READY at t+{i*2}s!")
            break
        time.sleep(2)

    if not fb_found:
        print("ERROR: Device ELISH_SERIAL not seen in fastboot within timeout.")
        sys.exit(1)

    # Fastboot boot
    print(f"Booting: {FB} -s ELISH_SERIAL boot {IMG}")
    res = subprocess.run([FB, "-s", "ELISH_SERIAL", "boot", IMG], capture_output=True, text=True, timeout=30)
    print("Fastboot stdout:\n", res.stdout)
    if res.stderr:
        print("Fastboot stderr:\n", res.stderr)
    if res.returncode != 0:
        print(f"ERROR: Fastboot failed with code {res.returncode}")
        sys.exit(1)

    print("Boot command delivered successfully. Waiting for Windows boot and SSH...")

    # Wait for SSH
    ips = ["192.0.2.1", "192.0.2.1", "192.0.2.1"]
    ssh_up = False
    active_ip = None
    for i in range(60):
        time.sleep(3)
        for ip in ips:
            if check_ssh(ip):
                ssh_up = True
                active_ip = ip
                break
        if ssh_up:
            print(f"SSH is UP at {active_ip} after ~{i*3}s!")
            break
        if i % 5 == 0:
            print(f"Waiting for SSH... (~{i*3}s)")

    if not ssh_up:
        print("TIMEOUT waiting for SSH.")
        sys.exit(2)

    print(f"=== Boot complete! Tablet alive at {active_ip} ===")

if __name__ == '__main__':
    main()
