import subprocess, base64

def run_ps(ps_code):
    b64 = base64.b64encode(ps_code.encode('utf-16le')).decode('ascii')
    cmd = f"powershell -NoProfile -EncodedCommand {b64}"
    res = subprocess.run(
        ['ssh', '-o', 'StrictHostKeyChecking=no', '-i', 'C:/elish-pc/secrets/elish_ed25519', 'user@192.0.2.1', cmd],
        capture_output=True, text=True, encoding='cp866', errors='replace'
    )
    return res.stdout, res.stderr

script = r'''
$devs = Get-PnpDevice
$filtered = $devs | Where-Object { 
    $_.FriendlyName -match 'button|gpio|lid|sensor|fingerprint|spi|hid' -or 
    $_.HardwareID -match 'PNP0C40|ACPI0011|PNP0C0D|QCOM0530|QCOM02B5|ACPI\\BTNS|ACPI\\LID'
}
$filtered | Select-Object Status, Class, FriendlyName, InstanceId | Format-Table -AutoSize | Out-String -Width 180
'''

out, err = run_ps(script)
print("STDOUT:\n", out)
if err:
    print("STDERR:\n", err)
