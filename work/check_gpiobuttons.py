import subprocess, base64

def run_ps(ps_code):
    b64 = base64.b64encode(ps_code.encode('utf-16le')).decode('ascii')
    cmd = f"powershell -NoProfile -EncodedCommand {b64}"
    res = subprocess.run(
        ['ssh', '-o', 'StrictHostKeyChecking=no', '-i', 'C:/elish-pc/secrets/elish_ed25519', 'user@192.0.2.1', cmd],
        capture_output=True, text=True, encoding='cp866', errors='replace'
    )
    return res.stdout

script = r'''
Get-ChildItem -Path C:\Windows\System32\drivers\gpiobuttons.sys -ErrorAction SilentlyContinue | Select-Object FullName, Length, LastWriteTime
Get-ChildItem -Path C:\Windows\System32\drivers\hidinterrupt.sys -ErrorAction SilentlyContinue | Select-Object FullName, Length, LastWriteTime
Select-String -Path C:\Windows\INF\*.inf -Pattern "PNP0C40" -ErrorAction SilentlyContinue | Select-Object Path, LineNumber, Line -First 5
'''

print(run_ps(script))
