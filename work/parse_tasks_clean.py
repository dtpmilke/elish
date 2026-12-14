import subprocess
import xml.etree.ElementTree as ET

ADB = r"C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"

tasks = [
    "elish-brightness-sync",
    "elish-adreno-present-check",
    "elish-dispcfg",
    "elish-itask",
    "elish-gpu-wd",
    "elish-d3d11draw",
    "elish-d3dtest",
    "Elish-R13-1fa9894d4c7e4c1b8b5248e9841742cd"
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
    # Clean null bytes if any
    text = text.replace('\x00', '')
    print(f"=== TASK: {t} ===")
    try:
        # Strip xmlns for easier parsing
        import re
        xml_clean = re.sub(r'\sxmlns="[^"]+"', '', text)
        root = ET.fromstring(xml_clean)
        enabled = root.findtext(".//Settings/Enabled", "true")
        print(f"  Enabled: {enabled}")
        principals = root.findall(".//Principals/Principal")
        for princ in principals:
            uid = princ.findtext("UserId", "")
            logon = princ.findtext("LogonType", "")
            print(f"  Principal: User={uid}, LogonType={logon}")
        triggers = root.find("Triggers")
        if triggers is not None:
            for trg in triggers:
                tag = trg.tag
                trg_en = trg.findtext("Enabled", "true")
                print(f"  Trigger: {tag} (Enabled={trg_en})")
                for sub in trg:
                    if sub.tag != "Enabled":
                        print(f"    {sub.tag}: {sub.text}")
        actions = root.find("Actions")
        if actions is not None:
            for act in actions:
                cmd = act.findtext("Command", "")
                args = act.findtext("Arguments", "")
                print(f"  Action: {cmd} {args}")
    except Exception as e:
        print(f"  XML parse error: {e}")
