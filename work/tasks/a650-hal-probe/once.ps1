param([Parameter(Mandatory)][string]$Tools)
$ErrorActionPreference='Stop'
$loader=Join-Path $PSScriptRoot '../towin-20261203/boot-windows.ps1'
if((Get-FileHash -LiteralPath $loader).Hash -ne 'E138972AC1B9ADE35570C8BC3DD36D5FDEAD41E676C3897875F51ECBCD7B5FDF'){throw 'Loader hash'}
& $loader -CheckOnly -PlatformToolsPath $Tools
$adb=Join-Path $Tools 'adb.exe'
$fb=Join-Path $Tools 'fastboot.exe'
$match=@(& $adb devices -l | Where-Object {$_ -match '^ELISH_SERIAL\s+device\s+.*product:elish\s+model:M2105K81AC\s+device:elish\b'})
if($LASTEXITCODE -or $match.Count -ne 1){throw 'Android identity'}
$match
$props=& $adb -s ELISH_SERIAL shell 'getprop ro.product.device; getprop ro.serialno; getprop sys.boot_completed; getprop ro.boot.slot_suffix'
if($LASTEXITCODE -or ($props -join ',') -ne 'elish,ELISH_SERIAL,1,_a'){throw 'Android props'}
$props
New-Item -Path (Join-Path $PSScriptRoot 'boot.attempt') -ItemType File -Value (Get-Date -Format o) | Out-Null
& $adb -s ELISH_SERIAL reboot bootloader
if($LASTEXITCODE){throw 'reboot request failed'}
for($i=0;$i -lt 60;$i++){
    Start-Sleep -Seconds 1
    $found=@(& $fb devices | Where-Object {$_ -match '^ELISH_SERIAL\s+fastboot\s*$'})
    if(!$LASTEXITCODE -and $found.Count -eq 1){
        $found
        & $loader -PlatformToolsPath $Tools -TimeoutSeconds 10
        return
    }
}
throw 'Fastboot unavailable'
