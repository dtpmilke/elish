param([ValidateRange(1,180)][int]$Seconds=90)
$ErrorActionPreference='Continue'
$adb='C:/Users/localuser/AppData/Local/Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools/adb.exe'
$deadline=[DateTime]::UtcNow.AddSeconds($Seconds)
while ([DateTime]::UtcNow -lt $deadline) {
    $state=& $adb -s ELISH_SERIAL get-state 2>$null
    if ($state -eq 'device') {
        $boot=& $adb -s ELISH_SERIAL shell getprop sys.boot_completed 2>$null
        if ($boot -eq '1') { 'ANDROID_BOOT_COMPLETED=1'; exit 0 }
    }
    Start-Sleep -Seconds 2
}
'ANDROID_TIMEOUT'
exit 1
