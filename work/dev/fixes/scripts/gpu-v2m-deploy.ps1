$ErrorActionPreference='Stop'
$svc='HKLM:\SYSTEM\CurrentControlSet\Services\QCDX'
if((Get-ItemProperty $svc).Start -ne 4 -or (Get-Service QCDX).Status -ne 'Stopped'){throw 'QCDX must be disabled and stopped'}
if(Test-Path C:\elish\gpu\armed){throw 'Watchdog already armed'}
if(Test-Path C:\elish\gpu\gpu-ok){throw 'Stale gpu-ok marker; inspect before deployment'}
$new='C:\elish\gpu\qcdxkm8250.v2m-cm3reset.signed.sys'
$expected='32EA6ACAF92A3B87B8D5B8F41DE2C5897EC033C1C70DA1E94AE65E4F65950DEB'
if((Get-FileHash $new -Algorithm SHA256).Hash -ne $expected){throw 'Candidate hash mismatch'}
if((Get-AuthenticodeSignature $new).Status -ne 'Valid'){throw 'Signature invalid'}
$target=(Get-ItemProperty $svc).ImagePath -replace '^\\SystemRoot',$env:SystemRoot
$baseline='425BF18209A80713AE635A8C36584A226C38F49AB1EF67DFC89D3D056469E6F2'
if((Get-FileHash $target -Algorithm SHA256).Hash -ne $baseline){throw 'Expected original v2a baseline'}
$backup='C:\elish\gpu\backup\v2m-pretest-20261104'
New-Item -ItemType Directory -Force $backup | Out-Null
if(Test-Path "$backup\qcdxkm8250.sys"){throw 'Backup already exists'}
Copy-Item -LiteralPath $target -Destination "$backup\qcdxkm8250.sys"
if((Get-FileHash "$backup\qcdxkm8250.sys" -Algorithm SHA256).Hash -ne $baseline){throw 'Backup verification failed'}
Get-FileHash "$backup\qcdxkm8250.sys" -Algorithm SHA256 | Format-List | Out-String
takeown /f $target /a | Out-Null
if($LASTEXITCODE -ne 0){throw 'takeown failed'}
icacls $target /grant '*S-1-5-32-544:F' | Out-Null
if($LASTEXITCODE -ne 0){throw 'icacls failed'}
Copy-Item -LiteralPath $new -Destination $target -Force
if((Get-FileHash $target -Algorithm SHA256).Hash -ne $expected){
  # полуправленный .sys в DriverStore недопустим: возвращаем v2a из проверенного бэкапа
  Copy-Item -LiteralPath "$backup\qcdxkm8250.sys" -Destination $target -Force
  $hb=(Get-FileHash $target -Algorithm SHA256).Hash
  if($hb -ne $baseline){throw "Deployed hash mismatch AND restore failed ($hb)"}
  throw 'Deployed hash mismatch; original restored from backup'
}
Get-AuthenticodeSignature $target | Format-List Status,StatusMessage | Out-String
Get-ItemProperty $svc | Select-Object Start,ImagePath | Format-List | Out-String
