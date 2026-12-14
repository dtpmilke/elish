$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$now=Get-Date
"NOW=$($now.ToString('o'))"
Get-Process -Name speed,AutoRun,setup,ikernel,IDriver -ErrorAction SilentlyContinue |
    Select-Object ProcessName,Id,SessionId,StartTime | Format-Table -AutoSize
$locations=@('C:\Games\Need for Speed Underground',
    'C:\Program Files (x86)\EA GAMES\Need for Speed Underground',
    'C:\Program Files\EA GAMES\Need for Speed Underground')
foreach ($base in 'HKLM:\SOFTWARE\WOW6432Node\EA GAMES','HKLM:\SOFTWARE\EA GAMES') {
    $key=Get-Item -LiteralPath "$base\Need For Speed Underground" -ErrorAction SilentlyContinue
    if ($key) {
        "NFS_INSTALL_KEY=$($key.Name)"
        foreach ($n in 'Install Dir','InstallDir','InstallPath') {
            $dir=$key.GetValue($n)
            if ($dir -is [string] -and $dir -match '^[A-Za-z]:\\') { $locations+=$dir }
        }
    }
}
$found=@(foreach ($dir in ($locations | Sort-Object -Unique)) {
    $path=Join-Path $dir 'speed.exe'
    if (Test-Path -LiteralPath $path -PathType Leaf) { Get-Item -LiteralPath $path }
})
"INSTALLED_EXE_COUNT=$($found.Count)"
foreach ($f in $found) {
    "EXE=$($f.FullName) VERSION=$($f.VersionInfo.FileVersion) SHA256=$((Get-FileHash -LiteralPath $f.FullName).Hash)"
}
function Read-Events($filter) {
    try { Get-WinEvent -FilterHashtable $filter -MaxEvents 350 -ErrorAction Stop }
    catch { if ($_.FullyQualifiedErrorId -notlike 'NoMatchingEventsFound,*') { throw } }
}
$elapsed=$now.AddMinutes(-50)
$pattern='(?i)\bspeed\.exe\b|Need for Speed|SafeDisc|SecDrv|LiveKernelEvent'
foreach ($filter in @(@{LogName='Application'; StartTime=$elapsed; Id=33,59,1000,1001,1002},
                     @{LogName='System'; StartTime=$elapsed; Id=4101,7000,7001,7026})) {
    $events=@(Read-Events $filter)
    "CHANNEL=$($filter.LogName) CANDIDATES=$($events.Count)"
    $events | ForEach-Object {
        $data=($_.Properties | ForEach-Object Value) -join ' '
        $hit=[regex]::Match($data,$pattern)
        if ($hit.Success -or $_.Id -eq 4101) {
            $codes=([regex]::Matches($data,'(?i)\b(?:0x)?c[0-9a-f]{7}\b') | ForEach-Object Value | Select-Object -Unique -First 4) -join ','
            [pscustomobject]@{At=$_.TimeCreated.ToString('o'); Id=$_.Id; Provider=$_.ProviderName; Marker=$hit.Value; Codes=$codes}
        }
    } | Select-Object -First 20 | Format-Table -AutoSize
}
