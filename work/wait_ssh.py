import subprocess
import time
import sys

SSH_EXE = r"C:\Program Files\Git\usr\bin\ssh.exe"
KEY = r"C:\elish-pc\secrets\elish_ed25519"
ips = ["192.0.2.1", "192.0.2.1", "192.0.2.1"]

print("Waiting for Windows to boot and SSH to come online...")
start_t = time.time()

for attempt in range(45):
    elapsed = int(time.time() - start_t)
    for ip in ips:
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
                print(f"SUCCESS: SSH is UP at {ip} after {elapsed}s! Output: {res.stdout.strip()}")
                sys.exit(0)
        except Exception:
            pass
    if attempt % 4 == 0:
        print(f"Still waiting... ({elapsed}s elapsed)")
    time.sleep(2)

print(f"TIMEOUT: SSH did not respond within {int(time.time() - start_t)}s.")
sys.exit(1)
