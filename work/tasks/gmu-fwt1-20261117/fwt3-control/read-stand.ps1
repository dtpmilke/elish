$ErrorActionPreference = 'Stop'
$cv = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
$control = 'HKLM:\SYSTEM\CurrentControlSet'
"WINDOWS=$($cv.EditionID) DISPLAY=$($cv.DisplayVersion) BUILD=$($cv.CurrentBuild).$($cv.UBR)"
"BOOT_OPTIONS=$((Get-ItemProperty "$control\Control").SystemStartOptions)"
$values = [ordered]@{
    'Services\QCDX' = @('Start'); 'Services\qcpep8250' = @('Start', 'EnableProcessorManagement');
    'Services\qcpep8250\Parameters' = @('EnableProcessorManagement'); 'Services\elishusb' = @('Start');
    'Enum\ACPI\QCOM0597\0' = @('ConfigFlags'); 'Control\GraphicsDrivers' = @('TdrDelay', 'TdrDdiDelay', 'TdrLimitCount', 'TdrLevel')
}
foreach ($path in $values.Keys) {
    $entry = Get-ItemProperty "$control\$path" -ErrorAction SilentlyContinue
    foreach ($name in $values[$path]) { "$path $name=$($entry.$name)" }
}
"QCDX_OVERRIDE=$(Test-Path "$control\Services\QCDX\StartOverride")"
"DISABLE_EXTERNAL=$((Get-ItemProperty 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\DISPLAY').DisableExternal)"
$drivers = 'QCDX','qcpep','elishusb','qcwlan','elishbat','nvtbb','elishwav','elishbl','elishtsens'
Get-CimInstance Win32_SystemDriver | Where-Object { $name=$_.Name; @($drivers | Where-Object { $name -like "$_*" }).Count -gt 0 } |
    ForEach-Object {
        $p = $_.PathName.Trim('"') -replace '^\\SystemRoot', $env:SystemRoot -replace '^\\\?\?\\', ''
        if ($p -match '^System32\\') { $p = Join-Path $env:SystemRoot $p }
        $hash = if (Test-Path -LiteralPath $p -PathType Leaf) { (Get-FileHash -LiteralPath $p -Algorithm SHA1).Hash }
        "DRIVER=$($_.Name) STATE=$($_.State) SHA1=$hash PATH=$p"
    }
& 'C:\Users\user\fw.ps1'
'BCD_DEBUG_OBJECT'
$bcd = 'S:\EFI\Microsoft\Boot\BCD'
if (Test-Path -LiteralPath $bcd) {
    $entry = & bcdedit.exe /store $bcd /enum '{69680f4d-d8d9-11f1-a795-000000005aad}' /v
    $entry | Where-Object { $_ -notmatch '(?i)secret|key' }
} else { 'EXPLICIT_BCD_NOT_VISIBLE' }
