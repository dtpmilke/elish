# e1g-logs.ps1 — только чтение: журналы Dxgkrnl / Kernel-PnP / CodeIntegrity за окно gpu-arm; вывод XML-полей в UTF-8.
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$t0 = Get-Date '2026-11-11 23:09:30'; $t1 = Get-Date '2026-11-11 23:12:00'
$logs = Get-WinEvent -ListLog * -EA SilentlyContinue | ? { $_.LogName -match 'Dxgkrnl|Kernel-PnP|CodeIntegrity|Display|UserPnp|DeviceSetup' -and $_.RecordCount -gt 0 } | % LogName
"logs: " + ($logs -join '; ')
foreach ($l in @('System') + $logs) {
  Get-WinEvent -FilterHashtable @{LogName=$l; StartTime=$t0; EndTime=$t1} -EA SilentlyContinue | Sort-Object TimeCreated | % {
    $x = [xml]$_.ToXml()
    $d = ($x.Event.EventData.Data | % { "$($_.Name)=$($_.'#text')" }) -join ' | '
    "{0:HH:mm:ss.fff} [{1}] {2} id={3} :: {4}" -f $_.TimeCreated, $l, $_.ProviderName, $_.Id, $d
  }
}
