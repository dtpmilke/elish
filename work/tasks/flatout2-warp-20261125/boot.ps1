$ErrorActionPreference = 'Stop'
$base = 'C:/Users/localuser/AppData/Local/Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools'
$adb = "$base/adb.exe"
$fastboot = "$base/fastboot.exe"
$image = 'C:/elish-pc/data/xe/elish-gpu/next/img/Mu-elish-dcvs1-pep12c-soid3-bdfsid.img'
$expected = 'B635AACA79B5C25D79BF10758851A70A8EB2DB7F74BC019FD1E0731E71D3FEC2'
Start-Transcript -Path "$PSScriptRoot/boot.log"
try {
    $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $image).Hash
    "Image: $image`nSHA-256: $actual"
    if ($actual -ne $expected) { throw 'UEFI SHA-256 mismatch' }
    'adb devices -l'
    $devices = & $adb devices -l
    $devices
    if ($LASTEXITCODE -or -not ($devices -match '^ELISH_SERIAL\s+device\s+product:elish\s')) { throw 'Exact ADB device not found' }
    'adb -s ELISH_SERIAL shell getprop sys.boot_completed'
    $completed = & $adb -s ELISH_SERIAL shell getprop sys.boot_completed
    $completed
    if ($LASTEXITCODE -or $completed -ne '1') { throw 'Android boot not confirmed' }
    'adb -s ELISH_SERIAL reboot bootloader'
    & $adb -s ELISH_SERIAL reboot bootloader
    if ($LASTEXITCODE) { throw "adb reboot failed ($LASTEXITCODE)" }
    'fastboot devices'
    $deadline = (Get-Date).AddSeconds(30)
    do {
        $devices = & $fastboot devices
        if ($LASTEXITCODE) { throw "fastboot devices failed ($LASTEXITCODE)" }
        if ($devices -match '^ELISH_SERIAL\s+fastboot\s*$') { break }
        Start-Sleep -Milliseconds 750
    } while ((Get-Date) -lt $deadline)
    $devices
    if (-not ($devices -match '^ELISH_SERIAL\s+fastboot\s*$')) { throw 'Timeout waiting for ELISH_SERIAL fastboot' }
    "fastboot -s ELISH_SERIAL boot $image"
    cmd.exe /d /c "`"$fastboot`" -s ELISH_SERIAL boot `"$image`" 2>&1"
    if ($LASTEXITCODE) { throw "fastboot boot failed ($LASTEXITCODE)" }
    "BOOT_SENT $(Get-Date -Format o)"
} catch {
    Write-Host $_
    throw
} finally {
    Stop-Transcript
}
