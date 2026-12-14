$ErrorActionPreference = 'Stop'
$adb = 'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe'
$install = Join-Path $PSScriptRoot 'offline-install.log'
if (-not (Select-String -LiteralPath $install -Pattern '^WIFI_STARTUP_DISMOUNTED_VERIFY_WITH_ADB$')) {
    throw 'The Windows partition was not verified as dismounted'
}
$entry = Select-String -LiteralPath $install -Pattern '^WIFI_SYSTEM_SHA256=([0-9A-Fa-f]{64})$' | Select-Object -Last 1
if (-not $entry) { throw 'No offline SYSTEM hash recorded' }
$expected = @{
    'Windows/System32/config/SYSTEM' = $entry.Matches[0].Groups[1].Value
    'Windows/System32/drivers/elishpcie.sys' = 'E6C2AF1833F2ED13EA952EF04097F6DC215126D7B0396753E122235D5D3166D8'
    'Windows/elish-wifi-startup/ElishWifiStartup.exe' = '65B6F040F5A269E08F9289414555C0F5C601F6756317916C82E496FE163AAB15'
    'Windows/elish-wifi-startup/retry.ps1' = 'D849B2F65405D81E064D312292A7E930FDBAACDD3F49B9DF7BFF4A41537B3AAA'
}
$command = 'set -e; d=/dev/block/by-name/win; m=/data/local/tmp/elish-wifi-verify-ro; test "$(readlink -f "$d")" = /dev/block/sda36; test ! -e "$m"; mkdir "$m"; if ! /system_ext/bin/mount.ntfs -o ro,norecover "$d" "$m"; then rmdir "$m"; exit 1; fi; trap "umount $m && rmdir $m" EXIT; for p in Windows/System32/config/SYSTEM Windows/System32/drivers/elishpcie.sys Windows/elish-wifi-startup/ElishWifiStartup.exe Windows/elish-wifi-startup/retry.ps1; do sha256sum "$m/$p"; done'
$lines = & $adb -s ELISH_SERIAL shell "su -c '$command'"
if ($LASTEXITCODE -ne 0) { throw 'ADB readback failed' }
foreach ($line in $lines) {
    if ($line -notmatch '^([0-9a-f]{64})\s+/data/local/tmp/elish-wifi-verify-ro/(.+)$') { throw 'Unexpected hash output' }
    $hash=$Matches[1]
    $path=$Matches[2]
    if ($expected[$path] -ne $hash) { throw "Readback mismatch: $path" }
    $expected.Remove($path)
    "VERIFIED $path $hash"
}
if ($expected.Count -ne 0) { throw 'Incomplete verification' }
'WIFI_STARTUP_PERSISTENCE_VERIFIED'
