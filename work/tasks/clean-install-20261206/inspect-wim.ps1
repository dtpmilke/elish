$isoVol = Get-Volume | Where-Object {
    $_.FileSystem -eq 'UDF' -and $_.DriveLetter -and (Test-Path -LiteralPath ("$($_.DriveLetter):\sources\install.wim"))
} | Select-Object -First 1
if (-not $isoVol) { throw 'ISO_NOT_MOUNTED' }
$wim = "$($isoVol.DriveLetter):\sources\install.wim"
$log = 'C:\elish-pc\work\tasks\clean-install-20261206\wim-info.log'
& dism.exe /Get-WimInfo /WimFile:$wim *>&1 | Out-File -LiteralPath $log -Encoding UTF8
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
