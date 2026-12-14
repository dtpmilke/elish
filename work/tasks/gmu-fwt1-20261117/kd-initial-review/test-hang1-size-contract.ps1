$ErrorActionPreference='Stop'
$task=Split-Path $PSScriptRoot -Parent
$source=Get-Content (Join-Path $task 'capture-hang1.ps1') -Raw
$start=$source.IndexOf('$expected=@{')
if($start -lt 0){throw 'Expected size-contract section missing'}
$fixture=Join-Path $PSScriptRoot 'hang-size-fixture'
New-Item -ItemType Directory -Force $fixture | Out-Null
$scriptPath=Join-Path $fixture 'sizes.ps1'
Set-Content $scriptPath ('param($KdDir,$Tag)' + "`r`n" + '$ErrorActionPreference="Stop"' + "`r`n" + $source.Substring($start)) -Encoding ascii
$base=@{'H'=0x1c00;'ring-hang-l0'=0x2800;'ring-hang-l1'=0x780;'ring-hang-l2'=0x280}
foreach($case in @('required-only','all-six','short-gpuring','short-readback','short-required','missing-required')) {
 $dir=Join-Path $fixture $case
 $log=Join-Path $dir 'log'
 New-Item -ItemType Directory -Force $log | Out-Null
 foreach($name in $base.Keys) {
  $path=Join-Path $log "test-$name.bin"
  if($case -eq 'missing-required' -and $name -eq 'H'){if(Test-Path $path){[IO.File]::Delete($path)};continue}
  $length=$base[$name]
  if($case -eq 'short-required' -and $name -eq 'H'){$length--}
  [IO.File]::WriteAllBytes($path,(New-Object byte[] $length))
 }
 if($case -in @('all-six','short-gpuring','short-readback')) {
  $ringSize=if($case -eq 'short-gpuring'){0xffff}else{0x10000}
  $readSize=if($case -eq 'short-readback'){0x17}else{0x18}
  [IO.File]::WriteAllBytes((Join-Path $log 'test-gpuring.bin'),(New-Object byte[] $ringSize))
  [IO.File]::WriteAllBytes((Join-Path $log 'test-mmu-readback.bin'),(New-Object byte[] $readSize))
 }
 $old=$ErrorActionPreference
 try {
  $ErrorActionPreference='Continue'
  $out=& powershell -NoProfile -ExecutionPolicy Bypass -File $scriptPath -KdDir $dir -Tag test 2>&1
  $code=$LASTEXITCODE
 } finally {$ErrorActionPreference=$old}
 $ok=$case -in @('required-only','all-six')
 if(($code -eq 0) -ne $ok){throw "FAIL $case exit=$code output=$out"}
 if($case -eq 'required-only' -and @($out|Where-Object{$_ -like 'OPTIONAL_UNAVAILABLE *'}).Count -ne 2){throw 'Optional absence not labelled'}
 "PASS $case exit=$code"
}
'PASS 6 isolated size-contract cases; no KD calls or device paths'
