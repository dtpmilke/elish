param([Parameter(Mandatory=$true)][ValidatePattern('^[A-Za-z0-9][A-Za-z0-9-]{0,39}$')][string]$Tag)
$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot '../../../tools/kd-v3/kdv3-lib.ps1')
$st=Get-KdStatus 'C:/kd'
if(-not $st.Alive -or $st.EffectiveState -ne 'no_debuggee' -or (Test-Path 'C:/kd/blocked-request.json')){throw 'Need prepared live no_debuggee harness without pending request'}
$image='C:/elish-pc/data/xe/elish-gpu/next/img/Mu-elish-dcvs1-pep12c-soid3.img'
if((Get-FileHash -LiteralPath $image -Algorithm SHA1).Hash -cne 'E3A1EA06999B7D56E35F63CF3601C49D9C717968'){throw 'UEFI full hash mismatch'}
$runs=Join-Path $PSScriptRoot '../../runs'
foreach($part in @('arm','android','debug-boot')){if(Test-Path (Join-Path $runs "$Tag-$part.log")){throw 'Fresh lifecycle log tag required'}}
$bash='C:/Program Files/Git/bin/bash.exe'
& $bash -lc 'bash C:/elish-pc/work/tasks/gmu-fwt1-20261117/remote-early1.sh arm' | Tee-Object (Join-Path $runs "$Tag-arm.log")
if($LASTEXITCODE -ne 0){throw 'Arm SSH did not complete; inspect actual READY/flush/bootsequence before any retry'}
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'wait-android-fwt4.ps1') -Seconds 55 | Tee-Object (Join-Path $runs "$Tag-android.log")
if($LASTEXITCODE -ne 0){throw 'Android completion not confirmed; temporary boot not sent'}
& $bash -lc 'bash C:/elish-pc/tools/boot/boot-pep12c.sh' | Tee-Object (Join-Path $runs "$Tag-debug-boot.log")
if($LASTEXITCODE -ne 0){throw 'Temporary boot failed; inspect exact serial/mode before continuing'}
$bootText=Get-Content -LiteralPath (Join-Path $runs "$Tag-debug-boot.log") -Raw
if($bootText -notmatch '(?m)^Booting\s+OKAY'){throw 'Temporary boot response unconfirmed; inspect current KD/serial, never restart a live target'}
'FAST_ARM_ANDROID_BOOT_FINISHED'
