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
$ids = @('ACPI\ACPI0011\0', 'ACPI\PNP0C0D\0', 'ACPI\QCOM2530\1', 'ACPI\QCOM0530\1', 'ACPI\QCOM250D\0')
foreach ($id in $ids) {
    Write-Host "=== Device: $id ==="
    $dev = Get-PnpDevice -InstanceId $id -ErrorAction SilentlyContinue
    if ($dev) {
        $dev | Format-List FriendlyName, Status, Class, Service, HardwareID
        $props = Get-PnpDeviceProperty -InstanceId $id -ErrorAction SilentlyContinue
        $drv = $props | Where-Object { $_.KeyName -eq 'DEVPKEY_Device_Driver' } | Select-Object -ExpandProperty Data
        $inf = $props | Where-Object { $_.KeyName -eq 'DEVPKEY_Device_DriverInfPath' } | Select-Object -ExpandProperty Data
        $desc = $props | Where-Object { $_.KeyName -eq 'DEVPKEY_Device_DeviceDesc' } | Select-Object -ExpandProperty Data
        Write-Host "Driver: $drv, Inf: $inf, Desc: $desc"
    } else {
        Write-Host "Not found"
    }
}
'''

print(run_ps(script))
