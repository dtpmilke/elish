$ErrorActionPreference = 'Continue'
$outDir = 'C:\elish\pkg\wifi_diag_out\phase2b'
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
if (Test-Path "$env:SystemRoot\elishpcie.log") {
    Get-Content "$env:SystemRoot\elishpcie.log" -Tail 200 | Set-Content (Join-Path $outDir 'elishpcie_tail.log') -Encoding utf8
}
$diag = New-Object System.Collections.Generic.List[string]
$diag.Add('=== elish-wifi.log tail ===')
if (Test-Path "$env:SystemRoot\elish-wifi.log") {
    Get-Content "$env:SystemRoot\elish-wifi.log" -Tail 15 | ForEach-Object { $diag.Add($_) }
}
$diag.Add('=== System Events (Kernel-Power/BugCheck last 15m) ===')
Get-WinEvent -FilterHashtable @{ LogName = 'System'; StartTime = (Get-Date).AddMinutes(-15) } -ErrorAction SilentlyContinue |
    Where-Object { $_.Id -in @(41, 1001, 6008) -or $_.ProviderName -match 'BugCheck|Kernel-Power|WER' } |
    Select-Object -First 10 |
    ForEach-Object { $diag.Add("$($_.TimeCreated) [$($_.ProviderName) $($_.Id)] $($_.Message -replace '\r?\n', ' ')") }
$diag | Set-Content (Join-Path $outDir 'post_crash_diag.txt') -Encoding utf8
Get-Content (Join-Path $outDir 'post_crash_diag.txt')
