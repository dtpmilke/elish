param($Event,$Tag,$KdDir,[switch]$ValidateOnly)
"capture:$Event"|Add-Content (Join-Path $KdDir 'calls.txt')
if($ValidateOnly -or $Event -ne 'HANG'){return}
New-Item -ItemType Directory -Force (Join-Path $KdDir 'log')|Out-Null
foreach($pair in @{'H'=0x1c00;'gpuring'=0x10000;'mmu-readback'=0x18}.GetEnumerator()){
 [IO.File]::WriteAllBytes((Join-Path $KdDir "log/$Tag-$($pair.Key).bin"),(New-Object byte[] $pair.Value))
}
if($env:HANG2_TEST_CASE -eq 'SOURCECHANGE'){'changed'|Set-Content (Join-Path $KdDir 'source-boot-change')}
