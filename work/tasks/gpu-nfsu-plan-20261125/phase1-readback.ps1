$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED' -or -not [Environment]::Is64BitProcess) {
    throw 'Unexpected host or registry view'
}

$os = Get-CimInstance Win32_OperatingSystem
$service = Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'"
if ($service.State -ne 'Running') { throw 'QCDX is not running' }
$driver = ($service.PathName.Trim('"') -replace '^\\SystemRoot', $env:SystemRoot) -replace '^\\\?\?\\', ''
if ($driver -match '^System32\\') { $driver = Join-Path $env:SystemRoot $driver }
$driverHash = (Get-FileHash -LiteralPath $driver).Hash
if ($driverHash -ne '30D72E11DC727BF30CD55786F6908720338BCEA988383E924CEE0F9B446F26B6') {
    throw "Unexpected QCDX SHA-256: $driverHash"
}
'LAST_BOOT={0:o} NOW={1:o} QCDX_SHA256={2}' -f $os.LastBootUpTime, (Get-Date), $driverHash

$snapshot = 'C:\Games\elish-gpu-reg-rollback-20261125.json'
$snapshotHash = (Get-FileHash -LiteralPath $snapshot).Hash
if ($snapshotHash -ne 'C19ABC2E492A2B0281119E83A0AD2A5B613D3F464F2AE216FC594A59EA206BF5') {
    throw "Unexpected registry rollback SHA-256: $snapshotHash"
}
"ROLLBACK_SHA256=$snapshotHash"

function Assert-Values($keyPath, $expected) {
    $key = Get-Item -LiteralPath $keyPath
    foreach ($name in $expected.Keys) {
        $present = $key.GetValueNames() -contains $name
        if ($null -eq $expected[$name]) {
            if ($present) { throw "$keyPath\$name expected absent" }
            "$keyPath\$name=ABSENT"
        } else {
            if (-not $present -or $key.GetValueKind($name) -ne 'DWord' -or $key.GetValue($name) -ne $expected[$name]) {
                throw "$keyPath\$name expected DWORD $($expected[$name])"
            }
            "$keyPath\$name=$($expected[$name])"
        }
    }
}

$control = 'HKLM:\SYSTEM\CurrentControlSet\Control'
$dxkmd = 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD'
Assert-Values "$control\GraphicsDrivers" @{ TdrDelay = $null; TdrDdiDelay = $null; TdrLevel = 3 }
Assert-Values "$dxkmd\GRAPHICS" @{ FlushTLBOnEverySubmit = 1 }
Assert-Values 'HKLM:\SOFTWARE\Microsoft\Windows\Dwm' @{ OverlayTestMode = $null; OverlayMinFPS = $null }
foreach ($adapter in '0002', '0003') {
    Assert-Values "$control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\$adapter" @{ DisableDCVS = 1; MinClampPstate = $null; ForceActive = $null }
}
Assert-Values 'HKLM:\SYSTEM\CurrentControlSet\Services\elishbat' @{ Guard = 0 }
Assert-Values 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX' @{ Start = 3 }
'GPU_PHASE1_READBACK_OK'
