$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$g='HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers'
$q='HKLM:\SOFTWARE\QCOM\Drivers\DxKMD'
$s='HKLM:\SYSTEM\CurrentControlSet\Services\QCDX'
function Read-Values($Path,$Names) {
    $key=Get-Item -LiteralPath $Path -ErrorAction SilentlyContinue
    foreach ($n in $Names) {
        if ($key -and $n -in $key.GetValueNames()) { "$Path\$n=$($key.GetValue($n)) [$($key.GetValueKind($n))]" }
        else { "$Path\$n=MISSING" }
    }
}
Read-Values "$g\Scheduler" @('EnablePreemption')
Read-Values $g @('TdrLevel','TdrDelay','TdrDdiDelay','TdrLimitCount','TdrLimitTime','HwSchMode')
Read-Values "$q\DISPLAY" @('DisableExternal')
Read-Values "$q\GRAPHICS" @('EnableSystemCache','EnableSysCacheForGpuhtw')
Read-Values "$q\GRAPHICS\GRAPHICS_FREQ_CONTROL" @('MaxClampPstate')
Read-Values $s @('Start')
$svc=Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'"
$path=$svc.PathName.Trim('"') -replace '^\\SystemRoot',$env:SystemRoot
$path=$path -replace '^\\\?\?\\',''
if ($path -match '^System32\\') { $path=Join-Path $env:SystemRoot $path }
"QCDX=$($svc.State) SHA256=$((Get-FileHash -LiteralPath $path).Hash)"
