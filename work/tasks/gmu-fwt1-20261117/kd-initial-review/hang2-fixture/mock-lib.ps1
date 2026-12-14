function Get-KdStatus {
 param($Root)
 $boot=if((Test-Path (Join-Path $Root 'post-boot-change')) -or (Test-Path (Join-Path $Root 'source-boot-change'))){2}else{1}
 return [pscustomobject]@{Alive=$true;EffectiveState='break';BootId=$boot}
}
function Invoke-KdSend {
 param($KdDir,$Command,$TimeoutSeconds,[switch]$Continue,[switch]$Force)
 if($Continue -or $Force){throw 'No continue/force allowed in capture wrapper'}
 if($Command -notmatch 'EPOCH-STOP-PROOF' -or $Command -notmatch '@pc == qcdxkm8250\+0x1b798' -or $Command -notmatch '@x20 == @\$t18'){throw 'Epoch proof guards absent'}
 'proof'|Add-Content (Join-Path $KdDir 'calls.txt')
 $text="kd> kd> [EPOCH-STOP-PROOF]`r`npc=fffff8034001b798`r`nx20=ffffc48112340000`r`n"
 if($env:HANG2_TEST_CASE -eq 'BADPROOF'){$text='[EPOCH-WRONG-PC]'}
 return [pscustomobject]@{ExitCode=0;BootId=1;Output=$text}
}
