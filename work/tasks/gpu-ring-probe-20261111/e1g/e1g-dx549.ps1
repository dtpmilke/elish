[Console]::OutputEncoding = [Text.Encoding]::UTF8
Get-WinEvent -LogName 'Microsoft-Windows-DxgKrnl-Admin' -MaxEvents 40 -EA SilentlyContinue | Sort-Object TimeCreated | % {
  $x = [xml]$_.ToXml(); $d = ($x.Event.EventData.Data | % { "$($_.Name)=$($_.'#text')" }) -join ' | '
  "{0:MM-dd HH:mm:ss} id={1} :: {2}" -f $_.TimeCreated, $_.Id, $d }
