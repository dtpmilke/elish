param(
 [Parameter(Mandatory=$true)][ValidateSet('Install','Capture')][string]$Mode,
 [Parameter(Mandatory=$true)][ValidatePattern('^[A-Za-z0-9][A-Za-z0-9-]{0,39}$')][string]$Tag,
 [string]$KdDir='C:\kd',
 [ValidateSet('HANG','SMMU')][string]$SourceKind='HANG',
 [switch]$ValidateOnly
)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot '../../../../tools/kd-v3/kdv3-lib.ps1')

function Convert-CpHex([string]$Text) {
 if($Text -notmatch '^0x[0-9a-fA-F]{1,16}$'){throw 'Invalid hexadecimal identity'}
 return [Convert]::ToUInt64($Text.Substring(2),16)
}
function Format-CpHex([UInt64]$Value) { return ('0x{0:x16}' -f $Value) }
function Test-CpPointer([UInt64]$Value) { return (($Value -shr 48) -eq 0xffff -and ($Value -band 7) -eq 0) }
function New-CpGuard([string[]]$Conditions,[string]$Success,[string]$Failure,[string[]]$ReasonNames) {
 if($ReasonNames.Count -and ($ReasonNames.Count -ne $Conditions.Count -or @($ReasonNames | Where-Object {$_ -cnotmatch '^[A-Z][A-Z0-9_]*$'}).Count -or @($ReasonNames | Select-Object -Unique).Count -ne $ReasonNames.Count)){throw 'Invalid CP preflight reason names'}
 $c=$Success
 for($i=$Conditions.Count-1;$i -ge 0;$i--){$refusal=$Failure;if($ReasonNames.Count){$refusal+='; .echo [CP-PREFLIGHT-FAIL:'+$ReasonNames[$i]+']'};$c='.if ('+$Conditions[$i]+') { '+$c+' } .else { '+$refusal+' }'}
 return $c
}
function Test-CpMarker([string]$Text,[string]$Marker) {
 return [regex]::IsMatch($Text,'(?m)^\s*(?:(?:\d+:\s*)?kd>\s*)*'+[regex]::Escape($Marker)+'\s*$')
}
function Get-CpStopped([int64]$Boot) {
 $s=Get-KdStatus $KdDir
 if(-not $s.Alive -or $s.EffectiveState -ne 'break' -or $s.BootId -ne $Boot -or (Test-Path -LiteralPath (Join-Path $KdDir 'blocked-request.json'))){throw 'HOLD: same confirmed boot/stop without pending request required'}
 return $s
}
function Send-CpChecked([string]$Command,[int64]$Boot,[string]$Marker,[string]$RawPath) {
 if($Command.Length+128 -gt 3900){throw 'Command plus reserved ACK exceeds3900 characters'}
 if((Test-Path -LiteralPath $RawPath) -or (Test-Path -LiteralPath ($RawPath+'.interval.txt'))){throw 'Exclusive sender evidence already exists'}
 $null=Get-CpStopped $Boot
 $r=Invoke-KdSend -KdDir $KdDir -Command $Command -AllowDanger -TimeoutSeconds 7 -LockWaitSeconds 1
 # Preserve the sender result even for an unresolved request. Never continue on error.
 Save-CpJson $RawPath $r -Exclusive
 if($r.ExitCode -ne 0 -or $r.State -ne 'acknowledged' -or -not $r.Consumed -or $r.BootId -ne $Boot -or $r.TargetState -ne 'break' -or [string]::IsNullOrWhiteSpace($r.RequestId) -or $r.Ack -cne ('__KD_ACK_'+$r.RequestId+'_END__')){throw 'HOLD: CP sender contract failed'}
 # Sender Output omits ACK and may truncate. Read only its bounded interval.
 $a=[regex]::Match([string]$r.LogPos,'^(\d+):(\d+):(\d+)$');$z=[regex]::Match([string]$r.LogPosEnd,'^(\d+):(\d+):(\d+)$')
 if(-not $a.Success -or -not $z.Success -or $a.Groups[1].Value -ne $z.Groups[1].Value -or $a.Groups[3].Value -ne $z.Groups[3].Value){throw 'HOLD: rotated or invalid ACK interval'}
 $start=[int64]$a.Groups[2].Value;$end=[int64]$z.Groups[2].Value;$length=$end-$start
 if($length -le 0 -or $length -gt 131072){throw 'HOLD: ACK interval exceeds bound'}
 $gen=[int64]$a.Groups[1].Value;$ctime=[int64]$a.Groups[3].Value
 if([int64](Get-KdLogGen $KdDir) -ne $gen -or [int64](Get-KdLogCtime $KdDir) -ne $ctime){throw 'HOLD: current log identity differs before read'}
 $stream=[IO.File]::Open((Join-Path $KdDir 'out.log'),[IO.FileMode]::Open,[IO.FileAccess]::Read,[IO.FileShare]::ReadWrite)
 try {if($stream.Length -lt $end){throw 'HOLD: log shrank'};$null=$stream.Seek($start,[IO.SeekOrigin]::Begin);$buf=New-Object byte[] ([int]$length);$got=0;while($got -lt $length){$n=$stream.Read($buf,$got,[int]$length-$got);if($n -le 0){throw 'HOLD: incomplete log interval'};$got+=$n}}
 finally {$stream.Dispose()}
 if([int64](Get-KdLogGen $KdDir) -ne $gen -or [int64](Get-KdLogCtime $KdDir) -ne $ctime){throw 'HOLD: current log identity differs after read'}
 $text=[Text.Encoding]::UTF8.GetString($buf).Replace([string][char]0,'')
 Save-CpText ($RawPath+'.interval.txt') $text
 $ackMatches=[regex]::Matches($text,'(?m)^\s*(?:(?:\d+:\s*)?kd>\s*)*'+[regex]::Escape($r.Ack)+'\s*$')
 if($ackMatches.Count -ne 1){throw 'HOLD: expected exactly one anchored ACK in saved interval'}
 $ackMatch=$ackMatches[0]
 $r.Output=$text.Substring(0,$ackMatch.Index+$ackMatch.Length)
 if($Marker -ceq '[DRIVER-CP-PREFLIGHT-END]'){
  $reason=[regex]::Match($r.Output,'(?m)^\s*(?:(?:\d+:\s*)?kd>\s*)*\[CP-PREFLIGHT-FAIL:([A-Z][A-Z0-9_]*)\]\s*$')
  if($reason.Success){throw ('HOLD: CP preflight refused: '+$reason.Groups[1].Value)}
 }
 if(-not (Test-CpMarker $r.Output $Marker)){throw 'HOLD: anchored END absent before ACK'}
 $null=Get-CpStopped $Boot
 return $r
}
function Save-CpText([string]$Path,[string]$Text) {
 $bytes=[Text.UTF8Encoding]::new($false).GetBytes($Text)
 $f=[IO.File]::Open($Path,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
 try{$f.Write($bytes,0,$bytes.Length)}finally{$f.Dispose()}
}
function Save-CpJson([string]$Path,$Value,[switch]$Exclusive) {
 $bytes=[Text.UTF8Encoding]::new($false).GetBytes(($Value|ConvertTo-Json -Depth 12))
 if($Exclusive){$f=[IO.File]::Open($Path,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None);try{$f.Write($bytes,0,$bytes.Length)}finally{$f.Dispose()}}
 else { $tmp=$Path+'.tmp-'+[guid]::NewGuid().ToString('N');[IO.File]::WriteAllBytes($tmp,$bytes);[IO.File]::Replace($tmp,$Path,[NullString]::Value) }
}

$log=Join-Path $KdDir 'log'
if($KdDir -match '["\r\n;]' -or $KdDir -notmatch '^[A-Za-z]:[\\/]'){throw 'KdDir must be an absolute drive path without command metacharacters'}
$prefix=(Join-Path $log ($Tag+'-')).Replace('\','/')
$epochPath=Join-Path $log ($Tag+'-capture-epoch.json')
$armPath=Join-Path $log ($Tag+'-cp-arm.json')
$capturePath=Join-Path $log ($Tag+'-cp-capture.json')
$cpPath=Join-Path $log ($Tag+'-cp-state.bin')
$freshH=Join-Path $log ($Tag+'-cp-H.bin')
$freshL0=Join-Path $log ($Tag+'-cp-ring-l0.bin')
$reserved=$false
try {
 if($ValidateOnly){
  $h='0xffff800000001000';$d='0xffff800000003000';$ctx='0xffff800000005000';$kind=$SourceKind;$baseValue=Convert-CpHex '0xfffff80010000000';$boot=1;$epochHash='VALIDATE_ONLY';$hHash='VALIDATE_ONLY'
 } else {
  if(-not (Test-Path -LiteralPath $epochPath -PathType Leaf)){throw 'Missing source capture epoch'}
  $epoch=Get-Content -LiteralPath $epochPath -Raw|ConvertFrom-Json
  if($epoch.tag -cne $Tag -or [int64]$epoch.BootId -le 0){throw 'Invalid source tag/BootId'}
  $boot=[int64]$epoch.BootId
  if([string]$epoch.StopKind -cnotin @('HANG','SMMU')){throw 'Explicit source StopKind must be HANG or SMMU'}
  $kind=[string]$epoch.StopKind
  if($PSBoundParameters.ContainsKey('SourceKind') -and $SourceKind -cne $kind){throw 'Requested SourceKind differs from epoch'}
  $ctx=$null;$stopRva=0x1b798
  if($kind -ceq 'SMMU'){
   $stopRva=0x3bac;$ctxValue=Convert-CpHex $epoch.ContextAddress
   if(-not (Test-CpPointer $ctxValue)){throw 'Invalid source SMMU context address'}
   $ctx=Format-CpHex $ctxValue
  }
  $hValue=Convert-CpHex $epoch.HAddress;$baseValue=Convert-CpHex $epoch.ModuleBase
  if(-not (Test-CpPointer $hValue) -or -not (Test-CpPointer $baseValue) -or ($baseValue -band 0xfff) -ne 0 -or (Convert-CpHex $epoch.StopPC) -ne [UInt64]($baseValue+$stopRva)){throw 'Invalid source H/module/PC identity'}
  $hFile=Join-Path $log ($Tag+'-H.bin');$bytes=[IO.File]::ReadAllBytes($hFile)
  if($bytes.Length -ne 0x1c00){throw 'Wrong source H size'}
  $hHash=(Get-FileHash -LiteralPath $hFile -Algorithm SHA256).Hash.ToLowerInvariant()
  if($hHash -cne [string]$epoch.sha256.H){throw 'Source H hash mismatch'}
  $dValue=[BitConverter]::ToUInt64($bytes,0x13b8)
  if(-not (Test-CpPointer $dValue)){throw 'Source D is not an aligned kernel pointer'}
  $h=Format-CpHex $hValue;$d=Format-CpHex $dValue
  $epochHash=(Get-FileHash -LiteralPath $epochPath -Algorithm SHA256).Hash.ToLowerInvariant()
 }
 $shared=@(('$vvalid('+$h+',0x1c00)'),('dwo('+$h+'+0x78) == 0xdeadbeef'),('(dwo('+$h+'+0x7c) & 1) != 0'),('poi('+$h+'+0x13b8) == '+$d),('$vvalid('+$d+',0x140)'),('poi('+$d+') == qcdxkm8250+0x14c270'),('poi('+$d+'+0x20) == poi('+$h+'+0x10)'))
 $moduleGuard='qcdxkm8250 == '+(Format-CpHex $baseValue)
 $stopConditions=@($moduleGuard,'@pc == qcdxkm8250+0x190a4','dwo(qcdxkm8250+0x190a4) == 0x52800037')+$shared+('@x25 == '+$d)+@('$vvalid(@sp+0x78,0x38)')
 $action=New-CpGuard $stopConditions '.echo [DRIVER-CP-STATE-STOP]; r pc; r x25; r sp; dq @sp+0x78 L7' '.echo [DRIVER-CP-STATE-UNAVAILABLE]; g'
 $installConditions=@($moduleGuard,'@pc == qcdxkm8250+0x1b798','dwo(qcdxkm8250+0x1b794) == 0x52815f60','@w0 == 0xafb',('@x20 == '+$h),'@x20 == @$t18')+$shared+@('dwo(qcdxkm8250+0x190a4) == 0x52800037')
 $sharedReasons=@('H_VALID','H_MAGIC','H_FLAGS','H_D','D_VALID','D_VTABLE','D_OWNER')
 $preflightReasons=@('MODULE','SOURCE_PC','HANG_OPCODE','HANG_W0','HANG_X20','HANG_T18')+$sharedReasons+@('CP_OPCODE')
 if($kind -ceq 'SMMU'){
  $installConditions=@($moduleGuard,'@pc == qcdxkm8250+0x3bac',('@x21 == '+$ctx),'$vvalid(@x21,0x3c)','dwo(@x21+0x38) == 0','poi(@x21+0x20) != 0','(poi(@x21+0x20) >> 0n48) == 0xffff','(poi(@x21+0x20) & 7) == 0','$vvalid(poi(@x21+0x20),0x640)',('poi(poi(@x21+0x20)+0x638) == '+$h),('@$t18 == '+$h))+$shared+@('dwo(qcdxkm8250+0x190a4) == 0x52800037')
  $preflightReasons=@('MODULE','SOURCE_PC','SMMU_CONTEXT','SMMU_CONTEXT_VALID','SMMU_STATUS','SMMU_OBJECT_NONNULL','SMMU_OBJECT_KERNEL','SMMU_OBJECT_ALIGN','SMMU_OBJECT_VALID','SMMU_H','T18_H')+$sharedReasons+@('CP_OPCODE')
 }
 $preflight=New-CpGuard $installConditions '.echo [DRIVER-CP-PREFLIGHT]; bl; .echo [DRIVER-CP-PREFLIGHT-END]' '.echo [DRIVER-CP-INSTALL-UNAVAILABLE]' $preflightReasons
 $install=New-CpGuard $installConditions ('bp16 /1 qcdxkm8250+0x190a4 "'+$action+'"; bl16; .echo [DRIVER-CP-ARM-END]') '.echo [DRIVER-CP-INSTALL-UNAVAILABLE]'
 $captureActions=('.echo [DRIVER-CP-CAPTURE]; r pc; r x25; r sp; dq @sp+0x78 L7; .writemem "'+$prefix+'cp-state.bin" @sp+0x78 L?0x38; .writemem "'+$prefix+'cp-H.bin" '+$h+' L?0x1c00; .if ($vvalid(poi(qcdxkm8250+0x1c6b80),0x2800)) { .writemem "'+$prefix+'cp-ring-l0.bin" poi(qcdxkm8250+0x1c6b80) L?0x2800; .echo [DRIVER-CP-CAPTURE-END] } .else { .echo [DRIVER-CP-L0-UNAVAILABLE] }')
 $capture=New-CpGuard $stopConditions $captureActions '.echo [DRIVER-CP-CAPTURE-UNAVAILABLE]'
 foreach($c in @($preflight,$install,$capture)){if($c.Length+128 -gt 3900){throw 'Command plus reserved ACK exceeds3900 characters'};$test=Test-KdCommandLine -Line $c -AllowDanger;if(-not $test.Ok){throw ('Command validation: '+($test.Errors -join ','))}}
 if($ValidateOnly){[pscustomobject]@{Mode=$Mode;SourceKind=$kind;SyntheticIdentities=$true;PreflightCommand=$preflight;InstallCommand=$install;CaptureCommand=$capture}|ConvertTo-Json -Depth 6;return}
 $null=Get-CpStopped $boot
 if($Mode -eq 'Install'){
  if(Test-Path -LiteralPath $armPath){throw 'Exclusive CP arm tag already exists'}
  $preRaw=Join-Path $log ($Tag+'-cp-preflight-send.json')
  if(Test-Path -LiteralPath $preRaw){throw 'Exclusive preflight tag already exists'}
  $arm=[ordered]@{Tag=$Tag;Armed=$false;State='preflight_pending';H=$h;D=$d;BootId=$boot;SourceKind=$kind;ContextAddress=$ctx;EpochSHA256=$epochHash;SourceHSHA256=$hHash;CreatedUtc=[DateTime]::UtcNow.ToString('o');ObserverRVA='0x190a4';BreakpointId=16}
  Save-CpJson $armPath $arm -Exclusive;$reserved=$true
  $r=Send-CpChecked $preflight $boot '[DRIVER-CP-PREFLIGHT-END]' $preRaw
  $flat=[regex]::Replace($r.Output.Replace('`',''),'(?m)^\s*(?:(?:\d+:\s*)?kd>\s*)*','')
  if($flat -match '(?m)^\s*16\s+[ed]\s'){throw 'Breakpoint16 already in use'}
  $arm.State='install_pending';Save-CpJson $armPath $arm
  $r=Send-CpChecked $install $boot '[DRIVER-CP-ARM-END]' (Join-Path $log ($Tag+'-cp-install-send.json'))
  # bl16 must show the enabled resolved address bound to this source module.
  $expected=('{0:x16}' -f [UInt64]($baseValue+0x190a4))
  $flat=[regex]::Replace($r.Output.Replace('`',''),'(?m)^\s*(?:(?:\d+:\s*)?kd>\s*)*','')
  if($flat -notmatch ('(?m)^\s*16\s+e\s+'+$expected+'\b')){throw 'HOLD: installed one-shot address not confirmed by bl16'}
  $arm.Armed=$true;$arm.State='armed';$arm.InstallRequestId=$r.RequestId;$arm.InstallAck=$r.Ack;Save-CpJson $armPath $arm
  'DRIVER_CP_ARMED_STAYS_STOPPED'
 } else {
  $arm=Get-Content -LiteralPath $armPath -Raw|ConvertFrom-Json
  if($arm.Tag -cne $Tag -or $arm.Armed -isnot [bool] -or $arm.Armed -ne $true -or $arm.State -cne 'armed' -or [int64]$arm.BootId -ne $boot -or $arm.H -cne $h -or $arm.D -cne $d -or $arm.SourceKind -cne $kind -or $arm.ContextAddress -cne $ctx -or $arm.EpochSHA256 -cne $epochHash -or $arm.SourceHSHA256 -cne $hHash){throw 'CP arm/source identity mismatch'}
  foreach($f in @($cpPath,$freshH,$freshL0,$capturePath)){if(Test-Path -LiteralPath $f){throw 'Exclusive CP capture tag already used'}}
  $meta=[ordered]@{Tag=$Tag;State='capture_pending';BootId=$boot;H=$h;D=$d;EpochSHA256=$epochHash;CreatedUtc=[DateTime]::UtcNow.ToString('o');ExecutionPositionProven=$false}
  Save-CpJson $capturePath $meta -Exclusive;$reserved=$true
  $r=Send-CpChecked $capture $boot '[DRIVER-CP-CAPTURE-END]' (Join-Path $log ($Tag+'-cp-capture-send.json'))
  $hashes=[ordered]@{}
  foreach($f in @(@($cpPath,0x38),@($freshH,0x1c00),@($freshL0,0x2800))){if((Get-Item -LiteralPath $f[0]).Length -ne $f[1]){throw 'HOLD: wrong CP capture size'};$hashes[[IO.Path]::GetFileName($f[0])]=(Get-FileHash -LiteralPath $f[0] -Algorithm SHA256).Hash.ToLowerInvariant()}
  $meta.State='captured';$meta.RequestId=$r.RequestId;$meta.Ack=$r.Ack;$meta.SHA256=$hashes;Save-CpJson $capturePath $meta
  $arm.Armed=$false;$arm.State='captured';Save-CpJson $armPath $arm
  'DRIVER_CP_CAPTURED_STAYS_STOPPED'
 }
} catch {
 # A failed/pending install may already have armed bp16. Root must inspect/clear it.
 if($reserved){Write-Warning 'HOLD: observer or partial capture may exist; sole KD owner must reconcile bp16 and sender state. No automatic continue or rearm.'}
 throw
}
