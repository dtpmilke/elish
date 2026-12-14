$ErrorActionPreference = 'Stop'
$new = 'C:\elish\pkg\elishtsens-tc3.sys'; $want = '7b4fd8ec121d6bd62d72bded7d2aadf121a034c9'
$dst = 'C:\Windows\System32\drivers\elishtsens.sys'
if ((Get-FileHash $new -Algorithm SHA1).Hash.ToLower() -ne $want) { throw 'tc3 sha1' }
if ((Get-AuthenticodeSignature $new).Status -eq 'NotSigned') { throw 'tc3 not signed' }
$cur = (Get-FileHash $dst -Algorithm SHA1).Hash.ToLower()
"текущий elishtsens: $cur"
$bk = 'C:\elish\pkg\backup-tc3'; New-Item -ItemType Directory -Force $bk | Out-Null
Copy-Item $dst "$bk\elishtsens.$($cur.Substring(0,8)).sys" -Force
$pre = "$dst.pre-tc3"
if (Test-Path $pre) { Remove-Item $pre -Force }
Rename-Item $dst 'elishtsens.sys.pre-tc3'
Copy-Item $new $dst -Force
$h = (Get-FileHash $dst -Algorithm SHA1).Hash.ToLower(); if ($h -ne $want) { throw "после копии $h" }
"ok elishtsens = $h"
$k = 'HKLM:\SYSTEM\CurrentControlSet\Services'
"ThermCtl=" + (Get-ItemProperty "$k\elishtsens").ThermCtl + " elishepss Start=" + (Get-ItemProperty "$k\elishepss").Start
Write-VolumeCache -DriveLetter C
cmd /c 'bcdedit /store S:\EFI\Microsoft\Boot\BCD /bootsequence {69680f4d-d8d9-11f1-a795-000000005aad} 2>&1'
Write-VolumeCache -DriveLetter S -ErrorAction SilentlyContinue
'ready'
