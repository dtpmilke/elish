$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$since=[DateTimeOffset]::Parse('2026-11-25T21:04:00+04:00').LocalDateTime
$a=Get-WinEvent -FilterHashtable @{LogName='Application';ProviderName='Application Error';Id=1000;StartTime=$since} -MaxEvents 40
$a | ForEach-Object {
    $v=@($_.Properties | ForEach-Object Value)
    if ($v.Count -ge 8 -and $v[0] -eq 'speed.exe') {
        [pscustomobject]@{Time=$_.TimeCreated.ToString('o');Exe=$v[0];Version=$v[1];Module=$v[3];Exception=$v[6];Offset=$v[7]}
    }
} | Select-Object -First 8 | Format-Table -AutoSize
$s=Get-WinEvent -FilterHashtable @{LogName='System';ProviderName='Service Control Manager';Id=7000;StartTime=$since} -MaxEvents 30
$s | ForEach-Object {
    $v=@($_.Properties | ForEach-Object Value)
    if ($v.Count -ge 2 -and $v[0] -match 'SecDrv') {
        "SECDRV_EVENT=$($_.TimeCreated.ToString('o')) PARAM=$($v[1])"
    }
}
foreach ($path in @('F:\SPEED.EXE','C:\Program Files (x86)\EA GAMES\Need for Speed Underground\speed.exe')) {
    if (Test-Path -LiteralPath $path -PathType Leaf) {
        $file=Get-Item -LiteralPath $path
        "$($file.FullName) BYTES=$($file.Length) SHA256=$((Get-FileHash -LiteralPath $file.FullName).Hash)"
    }
}
