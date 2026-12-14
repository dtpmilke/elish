"""Versioned HANG7 resource wiring + allocation-gated HFI host snapshots. No target I/O."""
from pathlib import Path
h=Path(__file__).resolve().parent
def guard(conditions,action,label):
    for condition in reversed(conditions):
        action='.if ('+condition+') { '+action+' } .else { .echo ['+label+'] }'
    return action
q='@$t10'
a='@$t11'
s='@$t12'
actions=[".writemem '+$base+'hfi-q118.bin "+a+'+0x18 L?0x90',
         ".writemem '+$base+'hfi-q120obj.bin "+q+'+0x120 L?0x100',
         ".writemem '+$base+'hfi-qdata.bin "+a+'+0xb0 L?0x3000',
         '.echo [HFI-HOST-QUEUE-CAPTURE-END]']
queue='; '.join(actions)
profile_conditions=[s+' == @$t13','dwo('+q+') == @$t14','$vvalid('+s+',0x60)']
for i in range(3):
    profile_conditions += ['dwo('+s+f'+0x{i*0x20:x}) == {i}',
                           'dwo('+s+f'+0x{i*0x20+8:x}) == 0x400',
                           'poi('+s+f'+0x{i*0x20+0x18:x}) == ('+a+f'+0x{0xb0+i*0x1000:x})']
queue=guard(profile_conditions,queue,'HFI-PROFILE-REJECT')
queue='.if ((qwo(@$t18+0x1080) & 0x1000) != 0) { r $t13 = qcdxkm8250+0x1bc010; r $t14 = 2 } .else { r $t13 = qcdxkm8250+0x1bbf90; r $t14 = 1 }; '+queue
q_conditions=[q+' != 0','('+q+' >> 0n48) == 0xffff','('+q+' & 7) == 0','$vvalid('+q+',0x220)']
conditions=['poi(@$t18+0x228) == qcdxkm8250+0x26a170','poi(@$t18+0x230) == qcdxkm8250+0x26a220',
            'dwo('+q+'+0xc0) == 0x30b8','poi('+q+'+0xe0) != 0','dwo('+q+'+0x128) == 3',
            a+' != 0','('+a+' >> 0n48) == 0xffff','('+a+' & 7) == 0','$vvalid('+a+',0x30b8)',
            'poi('+q+'+0x108) == '+a,'poi('+q+'+0x118) == ('+a+'+0x18)']
queue=guard(conditions,queue,'HFI-QUEUE-UNAVAILABLE')
queue='r $t10 = poi(@$t18+0x1580); '+guard(q_conditions,'r $t11 = poi(@$t10+0xc8); r $t12 = poi(@$t10+0x120); '+queue,'HFI-QUEUE-UNAVAILABLE')
log=guard(['dwo(@$t18+0x1a40) == 0x4000','poi(@$t18+0x1a60) != 0',
           'poi(@$t18+0x1a48) != 0','(poi(@$t18+0x1a48) >> 0n48) == 0xffff',
           '$vvalid(poi(@$t18+0x1a48),0x4000)'],
          ".writemem '+$base+'gmu-log.bin poi(@$t18+0x1a48) L?0x4000; .echo [GMU-HOST-LOG-CAPTURE-END]",'GMU-HOST-LOG-UNAVAILABLE')
source=(h/'capture-hang6-base.ps1').read_text(encoding='utf-8-sig')
old=" '.echo [HANG-CAPTURE-END]'"
assert source.count(old)==1
# Separate ACKed commands, each with the original complete HANG ownership guards.
# Reserve space below KD's 4096-character input limit for the sender's ACK echo.
validation="""$extraCommands=@(
 ('QUEUE_PLACEHOLDER; .echo [HFI-SUPPLEMENT-END]'),
 ('LOG_PLACEHOLDER; .echo [HFI-SUPPLEMENT-END]')
)
$extraGuarded=@()
foreach($extra in $extraCommands){
 foreach($condition in $guards[($guards.Count-1)..0]){$extra='.if ('+$condition+') { '+$extra+' } .else { .echo [HANG-WRONG-STOP] }'}
 $extraTest=Test-KdCommandLine -Line $extra -AllowDanger
 if(-not $extraTest.Ok -or $extra.Length -gt 3900){throw "Invalid/oversize HFI supplement length=$($extra.Length) errors=$($extraTest.Errors -join ',')"}
 $extraGuarded+=,$extra
}
if($command.Length -gt 3900){throw 'Oversize core command'}
if($ValidateOnly){"VALIDATED HANG $($command.Length) characters; EXTRAS $(($extraGuarded | ForEach-Object {$_.Length}) -join ',')";return}
""".replace('QUEUE_PLACEHOLDER',queue).replace('LOG_PLACEHOLDER',log)
old='if($ValidateOnly){"VALIDATED HANG $($command.Length) characters";return}'
assert source.count(old)==1
source=source.replace(old,validation)
old="foreach($part in @{'gpuring'=0x10000;"
assert source.count(old)==1
send="""$extraIndex=0
foreach($extra in $extraGuarded){
 $extraIndex++
 $extraResult=Invoke-KdSend -KdDir $KdDir -Command $extra -AllowDanger -TimeoutSeconds 5 -LockWaitSeconds 1
 $extraResult | ConvertTo-Json -Depth 8
 $extraBytes=[Text.UTF8Encoding]::new($false).GetBytes(($extraResult | ConvertTo-Json -Depth 8))
 $extraPath=Join-Path $KdDir "log/$Tag-hfi-supplement-$extraIndex-send.json"
 $extraFile=[IO.File]::Open($extraPath,[IO.FileMode]::CreateNew,[IO.FileAccess]::Write,[IO.FileShare]::None)
 try{$extraFile.Write($extraBytes,0,$extraBytes.Length)}finally{$extraFile.Dispose()}
 if($extraResult.ExitCode -ne 0 -or $extraResult.BootId -ne $state.BootId -or $extraResult.Output -notmatch '(?m)^\\s*(?:(?:\\d+:\\s*)?kd>\\s*)*\\[HFI-SUPPLEMENT-END\\]\\s*$'){throw 'HFI supplement unresolved/source stop changed; HOLD'}
}
$queueParts=@('hfi-q118','hfi-q120obj','hfi-qdata')
$queueFound=@($queueParts | Where-Object {Test-Path (Join-Path $KdDir "log/$Tag-$_.bin")})
if($queueFound.Count -ne 0 -and $queueFound.Count -ne 3){throw 'Partial HFI queue persistence; HOLD'}
"""
source=source.replace(old,send+old)
old="'memstore-rptr'=0x1c;'ring-state'=0x10}"
assert source.count(old)==1
source=source.replace(old,"'memstore-rptr'=0x1c;'ring-state'=0x10;'hfi-q118'=0x90;'hfi-q120obj'=0x100;'hfi-qdata'=0x3000;'gmu-log'=0x4000}")
def write(name,s):
    (h/name).write_text(s,encoding='utf-8-sig',newline='\r\n')
write('capture-hang7-base.ps1',source)
jobs=[('capture-hang6-hang.ps1','capture-hang7-hang.ps1',[("'capture-hang6-base.ps1'","'capture-hang7-base.ps1'"),("'buffer-review/HANG6/capture_ib_ram.py'","'buffer-review/HANG7/capture_ib_ram.py'")]),
      ('capture-hang6.ps1','capture-hang7.ps1',[("'capture-hang6-hang.ps1'","'capture-hang7-hang.ps1'"),("'buffer-review/HANG6/capture_ib_ram.py'","'buffer-review/HANG7/capture_ib_ram.py'")]),
      ('observe-hang6.ps1','observe-hang7.ps1',[("'capture-hang6.ps1'","'capture-hang7.ps1'"),
       ('$clear = Invoke-KdSend -KdDir $KdDir -Command "bc 12; bc 15"',
        '''if($event -eq 'HANG'){
                & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'native-wddm-review/driver-cp-snapshot.ps1') -Mode Install -Tag $Tag -KdDir $KdDir
                if($LASTEXITCODE -ne 0){throw 'Driver CP observer install unresolved; HOLD, inspect bp16 and sender state'}
            }
            $clear = Invoke-KdSend -KdDir $KdDir -Command "bc 12; bc 15"''')]),
      ('run-hang6.ps1','run-hang7.ps1',[("'observe-hang6.ps1'","'observe-hang7.ps1'")])]
for src,dst,changes in jobs:
    text=(h/src).read_text(encoding='utf-8-sig')
    for old,new in changes:
        assert text.count(old)==1,(src,old)
        text=text.replace(old,new)
    write(dst,text)
print('HANG7_PREPARED; new source/producer/broker independent review required')
