import subprocess
import os
import sys

ADB_BIN = r"C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"

def adb_shell(cmd_str):
    full_cmd = [ADB_BIN, '-s', 'ELISH_SERIAL', 'shell', f"su -c '{cmd_str}'"]
    res = subprocess.run(full_cmd, capture_output=True, text=True)
    return res.stdout, res.stderr, res.returncode

out, err, code = adb_shell('ls -1 /mnt/win/Windows/System32/Tasks')
print(f"Code: {code}")
print(f"Stdout:\n{out}")
if err:
    print(f"Stderr:\n{err}")

