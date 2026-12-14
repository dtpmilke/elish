$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
if ($env:COMPUTERNAME -ne 'EL' -or $env:PROCESSOR_ARCHITECTURE -ne 'ARM64') {
    throw 'Expected the EL ARM64 tablet.'
}
$device = 'ACPI\VEN_QCOM&DEV_2509&SUBSYS_MTP08250&REV_0002\0'
$sibling = 'ACPI\VEN_QCOM&DEV_2509&SUBSYS_MTP08250&REV_0002\1'
$system = 'SYSTEM\CurrentControlSet'
$enum = Get-ItemProperty -LiteralPath "HKLM:\$system\Enum\$device"
if ($enum.Service -ne 'qcsmmu' -or $enum.Driver -notmatch '^\{4d36e97d-e325-11ce-bfc1-08002be10318\}\\\d{4}$') {
    throw 'Unexpected PnP service or class key.'
}
$driver = Get-ItemProperty -LiteralPath "HKLM:\$system\Services\qcsmmu" -Name ImagePath
$path = $driver.ImagePath.Replace('\SystemRoot',$env:SystemRoot)
if ((Get-FileHash -LiteralPath $path).Hash -ne '9324E50E1A5980B27134DA1C60DC4D4BD2ADD34FCA1F8F2A5073A862FD8674AD') {
    throw 'Unexpected qcsmmu binary.'
}
$problem = (Get-PnpDeviceProperty -InstanceId $device -KeyName DEVPKEY_Device_ProblemCode).Data
$problemStatus = '{0:X8}' -f (Get-PnpDeviceProperty -InstanceId $device -KeyName DEVPKEY_Device_ProblemStatus).Data
$siblingProblem = (Get-PnpDeviceProperty -InstanceId $sibling -KeyName DEVPKEY_Device_ProblemCode).Data
if ($problem -ne 10 -or $problemStatus -ne 'E046020D' -or $siblingProblem -ne 0) {
    throw "Unexpected device state: MMU0=$problem 0x$problemStatus, MMU1=$siblingProblem."
}
$relative = "$system\Control\Class\$($enum.Driver)\0\S2CB\0x00\0x04\0x02"
$backup = Join-Path $env:USERPROFILE ('Elish-MMU0-MAP-before-{0:yyyyMMdd-HHmmss}.reg' -f (Get-Date))
$key = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($relative,$true)
if (-not $key) { throw 'MMU0 mapping key cannot be opened.' }
try {
    $old = [byte[]]$key.GetValue('MAP')
    if ($key.GetValueKind('MAP') -ne [Microsoft.Win32.RegistryValueKind]::Binary -or
        [BitConverter]::ToString($old) -ne 'FF-08-00-04-20') {
        throw 'MMU0 mapping differs from the archived failure.'
    }
    & reg.exe export "HKLM\$relative" $backup
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $backup)) { throw 'MMU0 MAP backup failed.' }
    $exported = Get-Content -LiteralPath $backup -Raw
    if ($exported -notmatch '(?im)^"MAP"=hex:ff,08,00,04,20\s*$') { throw 'Old MAP missing in backup.' }
    "BACKUP=$backup SHA256=$((Get-FileHash -LiteralPath $backup).Hash)"
    try {
        $key.SetValue('MAP',[byte[]](0xff,0x08,0x20,0x04,0x02),[Microsoft.Win32.RegistryValueKind]::Binary)
        $key.Flush()
        if ([BitConverter]::ToString($key.GetValue('MAP')) -ne 'FF-08-20-04-02') { throw 'MMU0 MAP verification failed.' }
        "MAP_PATH=HKLM\$relative"
        'MAP_BEFORE=FF-08-00-04-20 MAP_AFTER=FF-08-20-04-02'
    } catch {
        $key.SetValue('MAP',$old,[Microsoft.Win32.RegistryValueKind]::Binary)
        $key.Flush()
        throw
    }
} finally {
    $key.Dispose()
}
& pnputil.exe /restart-device $device
"RESTART_EXIT=$LASTEXITCODE"
& pnputil.exe /enum-devices /deviceid 'ACPI\QCOM2509'
& pnputil.exe /enum-devices /deviceid 'ACPI\QCOM253A'
