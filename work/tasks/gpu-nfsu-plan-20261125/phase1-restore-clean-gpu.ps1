$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }

# 1. Verify QCDX p2j
$svc = Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'"
$file = ($svc.PathName.Trim('"') -replace '^\\SystemRoot',$env:SystemRoot) -replace '^\\\?\?\\',''
if ($file -match '^System32\\') { $file = Join-Path $env:SystemRoot $file }
$expectedP2j = '30D72E11DC727BF30CD55786F6908720338BCEA988383E924CEE0F9B446F26B6'
if ($svc.State -ne 'Running' -or (Get-FileHash -Algorithm SHA256 -LiteralPath $file).Hash -ne $expectedP2j) {
    throw "QCDX p2j gate failed"
}

# 2. Close interactive apps cleanly & dismount NFSU staging ISOs
foreach ($pname in @('Speed','notepad','AutoRun')) {
    Get-Process -Name $pname -ErrorAction SilentlyContinue | ForEach-Object {
        $null = $_.CloseMainWindow()
        Start-Sleep -Milliseconds 300
        if (-not $_.HasExited) { Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue }
    }
}
foreach ($isoName in @('nfsu-disc1-install.iso','nfsu-disc2-install.iso')) {
    $isoPath = "C:\Games\NFSU-install-20261125\$isoName"
    if (Test-Path $isoPath) {
        Dismount-DiskImage -ImagePath $isoPath -ErrorAction SilentlyContinue | Out-Null
    }
}
Disable-ScheduledTask -TaskName 'elish-ui-prewarm' -ErrorAction SilentlyContinue | Out-Null
Unregister-ScheduledTask -TaskName 'elish-NFSU-install-20261125' -Confirm:$false -ErrorAction SilentlyContinue

# 3. Backup current registry values before modifying
$targets = @(
    @{ Sub='SYSTEM\CurrentControlSet\Control\GraphicsDrivers'; Del=@('TdrDelay','TdrDdiDelay'); Set=@{} },
    @{ Sub='SYSTEM\CurrentControlSet\Control\GraphicsDrivers\MemoryManager'; Del=@('DedicatedSegmentSize'); Set=@{} },
    @{ Sub='SOFTWARE\Microsoft\DirectX'; Del=@('MaxDedicatedVideoMemory'); Set=@{} },
    @{ Sub='SOFTWARE\Microsoft\Windows\Dwm'; Del=@('OverlayTestMode','OverlayMinFPS'); Set=@{} },
    @{ Sub='SOFTWARE\WOW6432Node\Khronos\Vulkan\Drivers'; Del=@('C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcvk_icd_arm64x.json'); Set=@{} },
    @{ Sub='SOFTWARE\QCOM\Drivers\DxKMD'; Del=@('MinClampPstate','MaxClampPstate','ForceActive'); Set=@{} },
    @{ Sub='SOFTWARE\QCOM\Drivers\DxKMD\DCVS'; Del=@('MinClampPstate','MaxClampPstate','PreventPowerCollapse','ForceActive'); Set=@{} },
    @{ Sub='SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS'; Del=@(); Set=@{ 'FlushTLBOnEverySubmit'=1 } },
    @{ Sub='SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS\GRAPHICS_FREQ_CONTROL'; Del=@('MinClampPstate','PreventPowerCollapse','ForceActive'); Set=@{} },
    @{ Sub='SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0002'; Del=@('MinClampPstate','ForceActive'); Set=@{ 'DisableDCVS'=1; 'HardwareInformation.MemorySize'=0 } },
    @{ Sub='SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0003'; Del=@('MinClampPstate','ForceActive'); Set=@{ 'DisableDCVS'=1; 'HardwareInformation.MemorySize'=0 } }
)

$backup = [ordered]@{
    Timestamp = (Get-Date -Format o)
    Host = $env:COMPUTERNAME
    DriverSHA256 = $expectedP2j
    Entries = @()
}

foreach ($t in $targets) {
    $k = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($t.Sub, $false)
    $snap = [ordered]@{ Sub=$t.Sub; Exists=($null -ne $k); Before=[ordered]@{} }
    if ($k) {
        try {
            $allNames = @($t.Del) + @($t.Set.Keys)
            foreach ($vn in $allNames) {
                if ($vn -in $k.GetValueNames()) {
                    $snap.Before[$vn] = @{ Kind=$k.GetValueKind($vn).ToString(); Value=$k.GetValue($vn) }
                } else {
                    $snap.Before[$vn] = $null
                }
            }
        } finally { $k.Dispose() }
    }
    $backup.Entries += $snap
}

$rollbackPath = 'C:\Games\elish-gpu-reg-rollback-20261125.json'
$jsonBytes = [Text.Encoding]::UTF8.GetBytes(($backup | ConvertTo-Json -Depth 6))
$fs = [IO.File]::Open($rollbackPath, [IO.FileMode]::Create)
try { $fs.Write($jsonBytes, 0, $jsonBytes.Length); $fs.Flush($true) } finally { $fs.Dispose() }

# 4. Apply clean Nov 22 baseline & flush every key
foreach ($t in $targets) {
    $k = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($t.Sub, $true)
    if (-not $k) { continue }
    try {
        foreach ($vn in $t.Del) {
            if ($vn -in $k.GetValueNames()) {
                $k.DeleteValue($vn)
                Write-Output ("DEL " + $t.Sub + "\" + $vn)
            }
        }
        foreach ($kv in $t.Set.GetEnumerator()) {
            $k.SetValue($kv.Key, [int]$kv.Value, [Microsoft.Win32.RegistryValueKind]::DWord)
            Write-Output ("SET " + $t.Sub + "\" + $kv.Key + "=" + $kv.Value)
        }
        $k.Flush()
    } finally { $k.Dispose() }
}

# Remove empty DxKMD\DCVS subkey if empty
$dcvsParent = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey('SOFTWARE\QCOM\Drivers\DxKMD', $true)
if ($dcvsParent) {
    try {
        $dcvs = $dcvsParent.OpenSubKey('DCVS', $false)
        if ($dcvs) {
            $cnt = $dcvs.ValueCount + $dcvs.SubKeyCount
            $dcvs.Dispose()
            if ($cnt -eq 0) {
                $dcvsParent.DeleteSubKey('DCVS')
                $dcvsParent.Flush()
                Write-Output 'DEL_KEY SOFTWARE\QCOM\Drivers\DxKMD\DCVS'
            }
        }
    } finally { $dcvsParent.Dispose() }
}

# 5. Clear FontCache so corrupted glyph atlas rebuilds cleanly
Stop-Service -Name FontCache -Force -ErrorAction SilentlyContinue
Start-Sleep -Milliseconds 500
Remove-Item 'C:\Windows\ServiceProfiles\LocalService\AppData\Local\FontCache\~FontCache-*.dat' -Force -ErrorAction SilentlyContinue
Start-Service -Name FontCache -ErrorAction SilentlyContinue

# 6. Safety check before reboot: elishbat Guard and QCDX Start
$bat = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\elishbat'
$qcdx = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX'
Write-Output ("POST_CHECK ELISHBAT_GUARD=" + $bat.Guard + " QCDX_START=" + $qcdx.Start + " ROLLBACK=" + $rollbackPath)
Write-Output "PHASE1_STAGED_OK"
