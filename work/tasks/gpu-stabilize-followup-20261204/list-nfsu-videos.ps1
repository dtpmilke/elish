$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$game = 'C:\Program Files (x86)\EA GAMES\Need for Speed Underground'
Get-ChildItem -LiteralPath $game -File -Recurse -ErrorAction Stop |
    Where-Object { $_.Extension -in '.bik','.mpg','.mpeg','.avi','.wmv','.mp4' } |
    Sort-Object Length -Descending |
    Select-Object -First 80 FullName,Length
'NFSU_VIDEO_LIST_OK'
