import subprocess

ADB = r"C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"

files = [
    "/mnt/win/elish/gpu/wake.ps1",
    "/mnt/win/elish/gpu/wake_backlight.ps1",
    "/mnt/win/elish/gpu/wake_session1.ps1",
    "/mnt/win/elish/gpu/shot.ps1",
    "/mnt/win/elish/register-sync.ps1",
    "/mnt/win/elish/brightness-sync.log",
    "/mnt/win/elish/gpu/shot.log"
]

for f in files:
    res = subprocess.run([ADB, "-s", "ELISH_SERIAL", "shell", f"su -c 'cat {f}'"],
                         capture_output=True, timeout=10)
    print(f"==================== {f} ====================")
    try:
        out = res.stdout.decode("utf-8")
    except Exception:
        out = res.stdout.decode("latin1", "ignore")
    print(out.strip())
