$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
"USER=$env:USERNAME"
Get-StartApps | Where-Object { $_.Name -match '(?i)ChatGPT|Codex|OpenAI' -or $_.AppID -match '(?i)ChatGPT|Codex|OpenAI' } | Select-Object Name,AppID | Format-List
Get-AppxPackage | Where-Object { $_.Name -match '(?i)ChatGPT|Codex|OpenAI' } | Select-Object Name,PackageFamilyName | Format-List
Get-Process -Name ChatGPT,Codex -ErrorAction SilentlyContinue | Select-Object ProcessName,Id,SessionId | Format-Table -AutoSize
