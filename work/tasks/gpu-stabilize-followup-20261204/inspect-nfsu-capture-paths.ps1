$ErrorActionPreference='Stop'
if($env:COMPUTERNAME -ne 'REDACTED'){throw 'Unexpected host'}
Get-ChildItem -LiteralPath 'C:\Games' -Force -ErrorAction SilentlyContinue |
  Where-Object { $_.Name -like 'elish-nfsu-gpu-20261204*' } |
  Select-Object FullName,Length,LastWriteTime,Attributes
Get-ChildItem -LiteralPath 'C:\Games\elish-nfsu-gpu-20261204-wpr' -Force -ErrorAction SilentlyContinue |
  Select-Object -First 20 FullName,Length,LastWriteTime,Attributes
