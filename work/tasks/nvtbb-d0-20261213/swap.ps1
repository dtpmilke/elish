param([ValidateSet('Check','Install','Restore','Repair')][string]$Mode='Check',[string]$InterruptedCopy)
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$adb="C:/Users/localuser/AppData/Local/Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools/adb.exe"
$a='../nvtbb-preflight-20261213/20261213-132139/nvtbb.sys'
$b='../../dev/signed/nvtbb-d0-20261213.sys'
$old='f7a67612ef4ebf45ca0eb9f056335afbfb909da1ea263e9472d53a7330a2003e'
$new='551d76d657aaa59765fea87128198082fee585584e9879d7606dcad5b82e11a2'
if((Get-FileHash $a).Hash -ne $old -or (Get-FileHash $b).Hash -ne $new){throw 'Local SHA256'}
if($Mode -eq 'Restore'){$old,$new=$new,$old; $b=$a}
if($Mode -eq 'Repair'){
 if(!$InterruptedCopy){throw 'Require separately collected and reviewed damaged SYS'}
 $old=(Get-FileHash -LiteralPath $InterruptedCopy).Hash.ToLowerInvariant()
 if($old -in $new,'f7a67612ef4ebf45ca0eb9f056335afbfb909da1ea263e9472d53a7330a2003e'){throw 'Not partial'}
 $new='f7a67612ef4ebf45ca0eb9f056335afbfb909da1ea263e9472d53a7330a2003e'
 $b=$a
}
$payload=[Convert]::ToBase64String([IO.File]::ReadAllBytes((Resolve-Path $b)),[Base64FormattingOptions]::InsertLineBreaks)
$script=(Get-Content swap.sh -Raw).Replace('__BEFORE__',$old).Replace('__AFTER__',$new).Replace('__DATA__',$payload).Replace([string][char]13,'')
if($Mode -eq 'Check'){
 $script | & 'C:\Program Files\Git\bin\bash.exe' -n
 if($LASTEXITCODE){throw 'shell syntax'}
 "PASS syntax and hashes $old $new";return
}
if((& $adb -s ELISH_SERIAL get-state) -ne 'device'){throw 'No device'}
if(((& $adb -s ELISH_SERIAL shell -T 'getprop ro.serialno; getprop ro.product.device; getprop sys.boot_completed') -join ',') -ne 'ELISH_SERIAL,elish,1'){throw 'Identity mismatch'}
($script+"# end") | & $adb -s ELISH_SERIAL shell -T "su -c 'sh -s'" | Tee-Object -Variable lines
if($LASTEXITCODE -or $lines -notcontains "AFTER_REMOUNT=$new" -or $lines -notcontains 'UNMOUNTED'){throw 'Swap not confirmed'}
