param($Tag,$KdDir,[switch]$ValidateOnly)
if($ValidateOnly){return}
New-Item -ItemType Directory -Force (Join-Path $KdDir 'log')|Out-Null
$parts=@{'faultinfo'=0x50;'ring-flt-l0'=0x2800;'ring-flt-l1'=0x780;'ring-flt-l2'=0x280}
if($env:HANG3_TEST_CASE -ne 'COREONLY'){$parts+=@{'H'=0x1c00;'gpuring'=0x10000;'mmu-readback'=0x18;'memstore'=0xc;'ring-state'=0x10}}
foreach($p in $parts.GetEnumerator()){[IO.File]::WriteAllBytes((Join-Path $KdDir "log/$Tag-$($p.Key).bin"),(New-Object byte[] $p.Value))}
if($env:HANG3_TEST_CASE -eq 'SOURCECHANGE'){'changed'|Set-Content (Join-Path $KdDir 'source-boot-change')}
