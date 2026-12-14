param($KdDir,$Tag)
$ErrorActionPreference="Stop"
$expected=@{'H'=0x1c00;'ring-hang-l0'=0x2800;'ring-hang-l1'=0x780;'ring-hang-l2'=0x280}
foreach($part in $expected.Keys){if((Get-Item (Join-Path $KdDir "log/$Tag-$part.bin")).Length -ne $expected[$part]){throw "Incomplete capture $part"}}
foreach($part in @{'gpuring'=0x10000;'mmu-readback'=0x18}.GetEnumerator()) {
 $path=Join-Path $KdDir "log/$Tag-$($part.Key).bin"
 if(Test-Path $path){if((Get-Item $path).Length -ne $part.Value){throw "Wrong optional capture size $($part.Key)"}}
 else{"OPTIONAL_UNAVAILABLE $($part.Key); see capture output"}
}
'CAPTURE_OK_HANG_HOST_RAM_ONLY'

