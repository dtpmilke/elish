import socket
import time
import subprocess

ips = ["192.0.2.1", "192.0.2.1", "192.0.2.1"]
ssh_key = r"C:\elish-pc\secrets\elish_ed25519"

def check_port(ip, port=22, timeout=1.0):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.settimeout(timeout)
    try:
        s.connect((ip, port))
        s.close()
        return True
    except:
        return False

print("Scanning for Windows SSH on tablet...")
for i in range(1, 31):
    for ip in ips:
        if check_port(ip):
            print(f"[{time.strftime('%H:%M:%S')}] PORT 22 OPEN ON {ip}!")
            # Try ssh
            cmd = ["ssh", "-i", ssh_key, "-o", "StrictHostKeyChecking=no", "-o", "ConnectTimeout=3", f"user@{ip}", "whoami"]
            res = subprocess.run(cmd, capture_output=True, text=True)
            print(f"SSH output: {res.stdout.strip()} (code {res.returncode})")
            if res.returncode == 0:
                print(f"WINDOWS_ONLINE: {ip}")
                exit(0)
    time.sleep(2)
print("TIMEOUT")
