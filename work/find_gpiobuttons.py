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
Get-ChildItem -Path C:\Windows -Filter "*gpiobuttons*" -Recurse -ErrorAction SilentlyContinue | Select-Object FullName
Get-ChildItem -Path C:\Windows -Filter "*hidinterrupt*" -Recurse -ErrorAction SilentlyContinue | Select-Object FullName
'''

print(run_ps(script))
