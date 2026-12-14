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
$bytes = [System.IO.File]::ReadAllBytes("C:\Windows\System32\drivers\msgpiowin32.sys")
$str = [System.Text.Encoding]::ASCII.GetString($bytes)
$matches = [System.Text.RegularExpressions.Regex]::Matches($str, '[A-Za-z0-9_\-\\\.\:]{4,}')
$matches | ForEach-Object { $_.Value } | Where-Object { $_ -match 'Power|Volume|Rotate|Home|Button|GHID|_DSD|Order|Resource' } | Select-Object -Unique
'''

print(run_ps(script))
