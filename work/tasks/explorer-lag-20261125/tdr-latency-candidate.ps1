param([ValidateSet('Check','SetDefaultDelay','Rollback')][string]$Mode='Check')
$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$svc=Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'"
$file=$svc.PathName.Trim('"') -replace '^\\SystemRoot',$env:SystemRoot
$file=$file -replace '^\\\?\?\\',''
if ($file -match '^System32\\') { $file=Join-Path $env:SystemRoot $file }
$expected='30D72E11DC727BF30CD55786F6908720338BCEA988383E924CEE0F9B446F26B6'
if ($svc.State -ne 'Running' -or (Get-FileHash -LiteralPath $file).Hash -ne $expected) {
    throw 'Not the tested p2j configuration'
}
$path='SYSTEM\CurrentControlSet\Control\GraphicsDrivers'
$journal='C:\Games\elish-tdr-delay-rollback-20261125.json'
$key=[Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($path,($Mode -ne 'Check'))
if (-not $key) { throw 'Cannot open expected GraphicsDrivers key' }
try {
    foreach ($n in 'TdrDelay','TdrDdiDelay','TdrLevel') {
        if ($n -notin $key.GetValueNames() -or $key.GetValueKind($n) -ne 'DWord') {
            throw "Unexpected or missing value: $n"
        }
    }
    $before=[int]$key.GetValue('TdrDelay')
    $ddi=[int]$key.GetValue('TdrDdiDelay')
    $level=[int]$key.GetValue('TdrLevel')
    if ($ddi -ne 10 -or $level -ne 3) { throw 'Unrelated TDR settings differ' }
    "MODE=$Mode TDR_DELAY_BEFORE=$before TDR_DDI_DELAY=$ddi TDR_LEVEL=$level"
    if ($Mode -eq 'Check') { return }
    if ($Mode -eq 'SetDefaultDelay') {
        if ($before -ne 10) { throw 'Expected original DWord 10' }
        $data=[pscustomobject]@{ Host=$env:COMPUTERNAME; DriverSHA256=$expected; Path=$path; Name='TdrDelay'; Original=$before; Trial=2 } |
            ConvertTo-Json -Compress
        $pending=[IO.File]::Open($journal,[IO.FileMode]::CreateNew)
        try {
            $bytes=[Text.Encoding]::UTF8.GetBytes($data)
            $pending.Write($bytes,0,$bytes.Length)
            $pending.Flush($true)
        } finally { $pending.Dispose() }
        $target=2
    } else {
        $saved=Get-Content -LiteralPath $journal -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($before -ne 2 -or $saved.Host -ne $env:COMPUTERNAME -or $saved.DriverSHA256 -ne $expected -or
            $saved.Path -ne $path -or $saved.Name -ne 'TdrDelay' -or $saved.Original -ne 10 -or $saved.Trial -ne 2) {
            throw 'Unexpected state or mismatched rollback evidence'
        }
        $target=10
    }
    $key.SetValue('TdrDelay',$target,[Microsoft.Win32.RegistryValueKind]::DWord)
    $key.Flush()
    if ($key.GetValue('TdrDelay') -ne $target -or $key.GetValue('TdrDdiDelay') -ne $ddi -or $key.GetValue('TdrLevel') -ne $level) {
        throw 'TDR policy readback failed'
    }
    "TDR_POLICY_STAGED OLD=$before NEW=$target; NO_REBOOT_PERFORMED"
} finally { $key.Dispose() }
