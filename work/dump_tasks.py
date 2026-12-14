import subprocess

ADB = r"C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"

tasks = [
    "elish-brightness-sync",
    "elish-adreno-present-check",
    "elish-dispcfg",
    "elish-itask",
    "elish-gpu-wd",
    "elish-d3d11draw",
    "elish-d3dtest"
]

for t in tasks:
    p = subprocess.run([ADB, "-s", "ELISH_SERIAL", "shell", f"su -c 'cat /mnt/win/Windows/System32/Tasks/{t}'"],
                       capture_output=True, timeout=10)
    data = p.stdout
    if not data:
        continue
    try:
        text = data.decode("utf-16")
    except Exception:
        text = data.decode("utf-8", "ignore")
    print(f"================ {t} ================")
    print(text.strip())
