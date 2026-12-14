$ErrorActionPreference='Stop'
$g='C:\Program Files (x86)\EA GAMES\Need for Speed Underground'
$b='C:\Games\elish-nfsu-wrapper-20261204\nfsu-warp.conf'
foreach($p in @((Join-Path $g 'd3d9.dll'),(Join-Path $g 'dgVoodoo.conf'),$b)){
  if(Test-Path -LiteralPath $p){'{0} SHA256={1} Length={2}' -f $p,(Get-FileHash -Algorithm SHA256 -LiteralPath $p).Hash,(Get-Item -LiteralPath $p).Length}else{"ABSENT $p"}
}
