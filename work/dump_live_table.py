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
$key = "HKLM:\HARDWARE\ACPI\SSD6\QCOMM_\ELSHHALL\00000001"
$val = (Get-ItemProperty -Path $key).'00000000'
[Convert]::ToBase64String($val)
'''

b64_data = run_ps(script).strip()
if b64_data:
    import base64 as b64_mod
    data = b64_mod.b64decode(b64_data)
    with open('c:/elish-pc/work/ELSHHALL_live.aml', 'wb') as f:
        f.write(data)
    print(f"Dumped ELSHHALL_live.aml: {len(data)} bytes")
else:
    print("Could not dump ELSHHALL")
