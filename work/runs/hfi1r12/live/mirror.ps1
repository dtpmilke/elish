$ErrorActionPreference='Continue'
$dir=$PSScriptRoot
$scp='C:/Program Files/Git/usr/bin/scp.exe'
$options=@('-q','-o','HostKeyAlias=192.0.2.1','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=3','-o','BatchMode=yes','-i','C:/elish-pc/secrets/elish_ed25519')
$deadline=(Get-Date).AddMinutes(10)
while (!(Test-Path "$dir/meta.json") -and (Get-Date) -lt $deadline) {Start-Sleep 2}
if (!(Test-Path "$dir/meta.json")) {throw 'Probe arm incomplete'}
$mirror=New-Item -ItemType Directory -Force "$dir/mirror"
$until=(Get-Date).AddMinutes(12)
do {
  & $scp @options -r 'user@192.0.2.1:/elish/pkg/r12frame1/result' "$mirror/" 2>$null
  if(Test-Path "$mirror/result/stopped.txt") {break}
  if((Get-Content C:/kd/status.json -Raw|ConvertFrom-Json).State -eq 'target_fatal'){break}
  Start-Sleep 2
} while((Get-Date) -lt $until)
Get-ChildItem "$mirror/result" -ErrorAction SilentlyContinue|Select Name,Length

