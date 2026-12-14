import subprocess
import sys
import tempfile
import os

ADB = r"C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"

script_content = sys.argv[1]

# Write to local temp file then push
with tempfile.NamedTemporaryFile("w", delete=False, newline="\n", encoding="utf-8") as f:
    f.write("#!/system/bin/sh\n" + script_content + "\n")
    local_path = f.name

try:
    p1 = subprocess.run([ADB, "-s", "ELISH_SERIAL", "push", local_path, "/data/local/tmp/run.sh"],
                        capture_output=True, text=True, timeout=10)
    if p1.returncode != 0:
        print("PUSH FAILED:", p1.stderr)
    p2 = subprocess.run([ADB, "-s", "ELISH_SERIAL", "shell", "su -c 'sh /data/local/tmp/run.sh'"],
                        capture_output=True, text=True, timeout=20, stdin=subprocess.DEVNULL)
    print("OUT:\n" + p2.stdout)
    if p2.stderr:
        print("ERR:\n" + p2.stderr)
    print("RC:", p2.returncode)
except Exception as ex:
    print("EXCEPTION:", ex)

finally:
    if os.path.exists(local_path):
        os.remove(local_path)

