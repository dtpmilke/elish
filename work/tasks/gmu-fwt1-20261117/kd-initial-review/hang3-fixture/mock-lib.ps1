function Get-KdStatus {
 param($Root)
 $boot=if((Test-Path (Join-Path $Root 'source-boot-change')) -or (Test-Path (Join-Path $Root 'post-boot-change'))){2}else{1}
 return [pscustomobject]@{Alive=$true;EffectiveState='break';BootId=$boot}
}
function Invoke-KdSend {
 param($KdDir,$Command,$TimeoutSeconds,[switch]$Continue,[switch]$Force)
 if($Continue -or $Force){throw 'Capture cannot resume/force'}
 foreach($required in @('@pc == qcdxkm8250+0x3bac','dwo(@x21+0x38) == 0','@$t18 == poi(poi(@x21+0x20)+0x638)')){if(-not $Command.Contains($required)){throw 'Missing same-stop source proof'}}
 $out="kd> kd> [SMMU-EPOCH-STOP-PROOF]`r`npc=fffff80340003bac`r`nx21=ffffc48112345600`r`n`$t18=ffffc48112340000`r`n"
 if($env:HANG3_TEST_CASE -eq 'BADPROOF'){$out='[SMMU-EPOCH-REJECT]'}
 return [pscustomobject]@{ExitCode=0;BootId=1;Output=$out}
}
