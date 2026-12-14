$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
if ($env:COMPUTERNAME -ne 'EL' -or $env:PROCESSOR_ARCHITECTURE -ne 'ARM64') { throw 'Expected the EL tablet.' }
$device = 'ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\0'
$gpu = Get-ItemProperty -LiteralPath "HKLM:\SYSTEM\CurrentControlSet\Enum\$device"
if ($gpu.Service -ne 'BasicDisplay') { throw 'GPU0 is not using the verified BasicDisplay fallback.' }
$relative = 'SYSTEM\CurrentControlSet\Enum\ACPI\QCOM251B\2&DABA3FF&0\Device Parameters\SubsystemLoad\GFXSUC'
$base = Join-Path $env:SystemRoot 'System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf'
$fw = Join-Path $base 'qcdxkmsuc8250.mbn'
$sibling = Join-Path $base 'qcdxkmsuc8280.mbn'
$hash = 'F6051BC3858D712FE1D707CD919B99AB363FB8512C5218384B129A3F2786405F'
if ((Get-FileHash -LiteralPath $fw).Hash -ne $hash) { throw 'Unexpected verified ZAP firmware hash.' }
$key = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($relative,$true)
if (-not $key) { throw 'GFXSUC key is missing or inaccessible.' }
$created = $false
try {
    if ($key.GetValue('MemoryAlignment') -ne 0x1000 -or $key.GetValue('MemoryReservation') -ne 0x5000 -or
        $key.GetValueNames() -contains 'MemoryAddress') { throw 'Unexpected GFXSUC baseline.' }
    $backup = Join-Path $env:USERPROFILE ('Elish-GFXSUC-before-{0:yyyyMMdd-HHmmss}.reg' -f (Get-Date))
    & reg.exe export "HKLM\$relative" $backup
    if ($LASTEXITCODE -ne 0 -or (Get-Content -LiteralPath $backup -Raw) -notmatch '(?im)^"MemoryReservation"=dword:00005000\s*$') {
        throw 'GFXSUC backup could not be verified.'
    }
    "GFXSUC_BACKUP=$backup SHA256=$((Get-FileHash -LiteralPath $backup).Hash)"
    try {
        if (-not (Test-Path -LiteralPath $sibling -PathType Leaf)) {
            $stage = Join-Path $env:TEMP ('Elish-ZAP-' + [guid]::NewGuid().ToString('N'))
            New-Item -ItemType Directory -Path $stage | Out-Null
            $name = Split-Path -Leaf $sibling
            $stagedFile = Join-Path $stage $name
            try {
                Copy-Item -LiteralPath $fw -Destination $stagedFile
                & robocopy.exe $stage $base $name /B /COPY:DAT /R:0 /W:0 /NJH /NJS /NP
                if ($LASTEXITCODE -ge 8) { throw "Verified firmware copy failed with Robocopy code $LASTEXITCODE." }
                $created = $true
            } finally {
                if (Test-Path -LiteralPath $stagedFile) { Remove-Item -LiteralPath $stagedFile }
                Remove-Item -LiteralPath $stage
            }
        }
        if ((Get-FileHash -LiteralPath $sibling).Hash -ne $hash) { throw 'Unexpected 8280 sibling firmware hash.' }
        $key.SetValue('MemoryReservation',0x1000,[Microsoft.Win32.RegistryValueKind]::DWord)
        $address = [BitConverter]::ToInt32([BitConverter]::GetBytes([uint32]2256666624),0)
        $key.SetValue('MemoryAddress',$address,[Microsoft.Win32.RegistryValueKind]::DWord)
        $key.Flush()
        if ($key.GetValue('MemoryReservation') -ne 0x1000 -or ('{0:X8}' -f $key.GetValue('MemoryAddress')) -ne '86820000') {
            throw 'GFXSUC readback failed.'
        }
        "GFXSUC_ALIGN=0x1000 RES=0x1000 ADDRESS=0x86820000 SIBLING_CREATED=$created"
    } catch {
        $key.SetValue('MemoryReservation',0x5000,[Microsoft.Win32.RegistryValueKind]::DWord)
        $key.DeleteValue('MemoryAddress',$false)
        $key.Flush()
        if ($created) { Remove-Item -LiteralPath $sibling -Force }
        throw
    }
} finally {
    $key.Dispose()
}
