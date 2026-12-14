param([switch]$SelfTest)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$mmu='ACPI\VEN_QCOM&DEV_2509&SUBSYS_MTP08250&REV_0002\1'
$gpu='ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E\0'
$pinned='9324E50E1A5980B27134DA1C60DC4D4BD2ADD34FCA1F8F2A5073A862FD8674AD'
function Test-ElishBaseline($devices,$state,$hash) {
    $m=@($devices | Where-Object { $_.PNPDeviceID -eq $mmu })
    $g=@($devices | Where-Object { $_.PNPDeviceID -eq $gpu })
    if($m.Count -ne 1 -or $g.Count -ne 1){return $false}
    foreach($d in @($m[0],$g[0])){
        if($d.Present -ne $true -or $null -eq $d.ConfigManagerErrorCode -or $d.ConfigManagerErrorCode -ne 0){return $false}
    }
    return ($m[0].Service -eq 'qcsmmu' -and $g[0].Service -eq 'BasicDisplay' -and $state -eq 'Running' -and $hash -eq $pinned)
}
if($SelfTest){
    $m=[pscustomobject]@{PNPDeviceID=$mmu;Service='qcsmmu';Present=$true;ConfigManagerErrorCode=0}
    $g=[pscustomobject]@{PNPDeviceID=$gpu;Service='BasicDisplay';Present=$true;ConfigManagerErrorCode=0}
    if(!(Test-ElishBaseline @($m,$g) Running $pinned)){throw 'valid baseline rejected'}
    if((Test-ElishBaseline @($m) Running $pinned) -or (Test-ElishBaseline @($m,$g,$g) Running $pinned) -or
       (Test-ElishBaseline @($m,$g) Stopped $pinned) -or (Test-ElishBaseline @($m,$g) Running bad)){throw 'invalid baseline'}
    $m.PNPDeviceID=$mmu.TrimEnd('1')+'0'
    if(Test-ElishBaseline @($m,$g) Running $pinned){throw 'wrong MMU'}
    $m.PNPDeviceID=$mmu
    $g.Service='qcdx'
    if(Test-ElishBaseline @($m,$g) Running $pinned){throw 'GPU in use'}
    $g.Service='BasicDisplay'
    $m.ConfigManagerErrorCode=43
    if(Test-ElishBaseline @($m,$g) Running $pinned){throw 'problem device'}
    'PASS 8 baseline cases'
    return
}
# Only on the separately identified tablet after boot and read authorization.
if($env:COMPUTERNAME -ne 'EL' -or $env:PROCESSOR_ARCHITECTURE -ne 'ARM64'){throw 'Expected EL native ARM64'}
$devices=@(Get-CimInstance Win32_PnPEntity | Where-Object {
    $_.PNPDeviceID -in @($gpu,$mmu) -or $_.Service -in @('nvtbb','qcpep','qcsmmu') -or $_.PNPClass -eq 'Display'
} | Select-Object PNPDeviceID,Service,Present,ConfigManagerErrorCode,Name)
$drivers=@(Get-CimInstance Win32_SystemDriver | Where-Object { $_.Name -in @('nvtbb','qcpep','qcsmmu','BasicDisplay') } |
    ForEach-Object {
        $path=$_.PathName.Trim('"') -replace '^\\SystemRoot\\',($env:SystemRoot+'\') -replace '^\\\?\?\\',''
        $hash=$null
        if($path -match '^[A-Za-z]:\\' -and (Test-Path -LiteralPath $path -PathType Leaf)){
            $hash=(Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash
        }
        [pscustomobject]@{Name=$_.Name; State=$_.State; File=$path; SHA256=$hash}
    })
$s=@($drivers | Where-Object Name -eq 'qcsmmu')
$ok=$s.Count -eq 1 -and (Test-ElishBaseline $devices $s[0].State $s[0].SHA256)
[pscustomobject]@{Time=(Get-Date -Format o); OS=[Environment]::OSVersion.Version.ToString(); Devices=$devices; Drivers=$drivers; BaselineMatched=$ok} | ConvertTo-Json -Depth 5
if(!$ok){throw 'Unexpected baseline. Stop.'}
