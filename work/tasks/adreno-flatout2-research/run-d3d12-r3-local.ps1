$ErrorActionPreference = 'Stop'
$target = 'user@192.0.2.1'
$opts = @('-o','HostKeyAlias=192.0.2.1','-o','StrictHostKeyChecking=yes','-o','BatchMode=yes',
    '-o','ConnectTimeout=5','-o','ServerAliveInterval=10','-i','C:/elish-pc/secrets/elish_ed25519')
$stage = 'C:/Games/elish-p2j-dgvoodoo-d3d12-r3'
$dest = Join-Path $PSScriptRoot 'd3d12-r3-result'
if (Test-Path -LiteralPath $dest) { throw 'Local results already exist' }
function Invoke-Tablet([string]$cmd) {
    $blob = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($cmd))
    & ssh @opts $target "powershell.exe -NoProfile -EncodedCommand $blob"
    if ($LASTEXITCODE) { throw "SSH exit $LASTEXITCODE" }
}
Invoke-Tablet @'
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
if ($env:COMPUTERNAME -ne 'REDACTED' -or $env:USERNAME -ne 'user') { throw 'Wrong target' }
New-Item -ItemType Directory -Path C:\Games\elish-p2j-dgvoodoo-d3d12-r3 | Out-Null
'@
$b = Join-Path $PSScriptRoot 'ab-build'
& scp @opts "$PSScriptRoot/run-ab.ps1" "$PSScriptRoot/capture-probe.ps1" "$b/probe-capture.exe" "$b/fl11.conf" "$b/warp.conf" "$b/d3d12.conf" "${target}:$stage/"
if ($LASTEXITCODE) { throw 'SCP upload failed' }
$runError = $null
try {
    Invoke-Tablet '& powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:\Games\elish-p2j-dgvoodoo-d3d12-r3\run-ab.ps1 -D3D12; exit $LASTEXITCODE'
} catch { $runError = $_ }
New-Item -ItemType Directory -Path $dest | Out-Null
& scp @opts "${target}:$stage/*" $dest
if ($LASTEXITCODE) { throw 'SCP retrieval failed' }
if (!(Test-Path -LiteralPath "$dest/complete.txt")) { throw "Incomplete dispatch; inspect saved results: $runError" }
Invoke-Tablet @'
$ErrorActionPreference='Stop'
$ProgressPreference='SilentlyContinue'
$name='elish-p2j-dgvoodoo-d3d12-r3'
$r="C:\Games\$name"
if ($env:COMPUTERNAME -ne 'REDACTED' -or $env:USERNAME -ne 'user') { throw 'Wrong target' }
if (Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue) { throw 'Task still present' }
$inputs='warp.conf','fl11.conf','d3d12.conf','run-ab.ps1','probe-capture.exe','capture-probe.ps1'
$outputs='d3d12.stdout','d3d12.stderr','run.log','complete.txt','screen.png','screen.stdout','screen.stderr'
$actual=@(Get-ChildItem -LiteralPath $r -Force)
if (@($actual | Where-Object { $_.PSIsContainer -or $_.Name -notin ($inputs+$outputs) }).Count) { throw 'Unexpected staging content' }
foreach ($file in $actual) { Remove-Item -LiteralPath $file.FullName }
Remove-Item -LiteralPath $r
'STAGING_REMOVED TASK_ABSENT'
'@ | Tee-Object -FilePath (Join-Path $dest 'cleanup.log')
if ($runError) { throw $runError }
