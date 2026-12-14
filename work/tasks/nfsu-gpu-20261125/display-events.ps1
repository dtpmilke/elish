$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected Windows host' }
$now = Get-Date
"NOW=$($now.ToString('o'))"
Get-PnpDevice -PresentOnly -Class Display | Select-Object FriendlyName,Status,Problem | Format-List
$filter = @{ LogName='System'; StartTime=$now.AddHours(-2); ProviderName=@('Display','Microsoft-Windows-DxgKrnl') }
$records = @(Get-WinEvent -FilterHashtable $filter -MaxEvents 30 -ErrorAction SilentlyContinue)
"DISPLAY_EVENTS=$($records.Count)"
$records | Select-Object TimeCreated, Id, ProviderName, LevelDisplayName | Format-Table -AutoSize
$wer = @(Get-WinEvent -FilterHashtable @{LogName='Application'; StartTime=$now.AddHours(-2); Id=1000,1001} -MaxEvents 100 -ErrorAction SilentlyContinue |
    Where-Object { $_.Message -match '(?i)LiveKernelEvent|dwm\.exe|qcdx|dxgkrnl' })
"MATCHED_WER_EVENTS=$($wer.Count)"
$wer | Select-Object -First 10 TimeCreated,Id,ProviderName,
    @{n='Kind'; e={[regex]::Match($_.Message,'(?i)LiveKernelEvent|dwm\.exe|qcdx|dxgkrnl').Value}} | Format-Table -AutoSize
$system = @(Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$now.AddMinutes(-30); Id=41,1001,4101} -MaxEvents 20 -ErrorAction SilentlyContinue)
"RECOVERY_EVENTS=$($system.Count)"
$system | Select-Object TimeCreated,Id,ProviderName | Format-Table -AutoSize
$watchdog = Join-Path $env:WINDIR 'LiveKernelReports\WATCHDOG'
if (Test-Path -LiteralPath $watchdog) {
    "WATCHDOG_DUMP_METADATA"
    Get-ChildItem -LiteralPath $watchdog -Filter '*.dmp' -File -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending | Select-Object -First 5 LastWriteTime,Name,Length | Format-Table -AutoSize
}
