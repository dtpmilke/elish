$ErrorActionPreference='Stop'
$dir='C:\elish-pc\work\tasks\bcd-log-test-20261108'
$fixed='C:\elish-pc\work\tasks\bcd-local-fix-20261108\BCD.fixed'
$esp='C:\elish-pc\work\tasks\esp-readback-20261108'
$result=[ordered]@{success=$false;scope='LOCAL DISPOSABLE COPIES ONLY';cases=@()}
function Hash([string]$p) { return (Get-FileHash -LiteralPath $p -Algorithm SHA256).Hash.ToLower() }
$inputs=@{}
try {
 $principal=New-Object Security.Principal.WindowsPrincipal([Security.Principal.WindowsIdentity]::GetCurrent())
 if(-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)){throw 'ADMIN REQUIRED'}
 if((Hash $fixed) -ne '8ab37b34a5cff112f5b48b090d829c67486ff1da92a57b83c28f2623049d6c30'){throw 'FIXED HASH MISMATCH'}
 foreach($p in @($fixed,(Join-Path $esp 'ESP-BCD.LOG'),(Join-Path $esp 'ESP-BCD.LOG1'),(Join-Path $esp 'ESP-BCD.LOG2'))){$inputs[$p]=Hash $p}
 foreach($name in @('old-logs','no-logs')) {
  $case=Join-Path $dir $name
  if(Test-Path -LiteralPath $case){throw 'REFUSE EXISTING CASE DIRECTORY'}
  [void](New-Item -ItemType Directory -Path $case)
  $store=Join-Path $case 'BCD'
  Copy-Item -LiteralPath $fixed -Destination $store
  if($name -eq 'old-logs'){
   foreach($suffix in @('.LOG','.LOG1','.LOG2')){Copy-Item -LiteralPath (Join-Path $esp ('ESP-BCD'+$suffix)) -Destination ($store+$suffix)}
  }
  $before=@{}
  foreach($f in Get-ChildItem -LiteralPath $case -File){$before[$f.Name]=Hash $f.FullName}
  $lines=& "$env:SystemRoot\System32\bcdedit.exe" /store $store /enum all /v 2>&1
  $rc=$LASTEXITCODE
  $lines | Out-File -LiteralPath (Join-Path $dir ($name+'-enum.txt')) -Encoding utf8
  $after=@{}
  foreach($f in Get-ChildItem -LiteralPath $case -File){$after[$f.Name]=Hash $f.FullName}
  $result.cases+=@{name=$name;exit=$rc;before=$before;after=$after}
  if($rc -ne 0){throw "BCDEDIT FAILED $name rc=$rc"}
 }
 foreach($p in $inputs.Keys){if((Hash $p) -ne $inputs[$p]){throw 'INPUT CHANGED'}}
 $result.inputsUnchanged=$true
 $result.success=$true
} catch {$result.error=$_.Exception.Message} finally {
 $result | ConvertTo-Json -Depth 8 | Out-File -LiteralPath (Join-Path $dir 'test-result.json') -Encoding utf8
}
if(-not $result.success){exit 1}
exit 0
