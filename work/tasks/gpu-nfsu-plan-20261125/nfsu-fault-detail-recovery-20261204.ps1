$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$event=Get-WinEvent -LogName Application -FilterXPath "*[System[EventRecordID=51260]]"
if ($event.Id -ne 1000 -or $event.ProviderName -ne 'Application Error') { throw 'Unexpected crash record' }
$fields=[ordered]@{}
foreach ($d in ([xml]$event.ToXml()).Event.EventData.Data) { $fields[$d.GetAttribute('Name')]=$d.InnerText }
[pscustomobject]$fields | ConvertTo-Json -Compress
$path='C:\ProgramData\Microsoft\Windows\WER\ReportArchive\AppCrash_Speed.exe_c5dd772535288a212f71d2b6942df2f444eea8_38144c77_116f703e-1815-4304-89e5-539d3711a43f'
if (Test-Path -LiteralPath $path) {
    Get-ChildItem -LiteralPath $path -File | Select-Object -First 12 Name,Length,LastWriteTimeUtc | ConvertTo-Json -Compress
    Get-Content -LiteralPath (Join-Path $path 'Report.wer') | Where-Object { $_ -match '^(Sig\[[0-9]\]\.(Name|Value)|LoadedModule\[\d+\]=.*(?:qcdx|d3d9|dxgi|widescreen|dinput8)|EventType|ReportIdentifier)' } | Select-Object -First 42
}
