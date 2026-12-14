# Offline regression: retired entrypoint must refuse without touching its KdDir.
$ErrorActionPreference = 'Stop'
$entry = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../../tools/kd-v3/kd-restart.ps1'))
$testDir = Join-Path $PSScriptRoot ('tmpcheck/restart-retired-' + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path (Join-Path $testDir 'log') -Force | Out-Null
[IO.File]::WriteAllText((Join-Path $testDir 'status.json'), '{"State":"break","Sentinel":true}')
[IO.File]::WriteAllText((Join-Path $testDir 'out.log'), 'sentinel log: keep intact')
[IO.File]::WriteAllText((Join-Path $testDir 'in.txt'), 'sentinel pending request')
[IO.File]::WriteAllText((Join-Path $testDir 'stop'), 'sentinel stop')
$before = @(Get-ChildItem -LiteralPath $testDir -File -Recurse | Sort-Object FullName | ForEach-Object {
    '{0}|{1}|{2}' -f $_.FullName, $_.LastWriteTimeUtc.Ticks, (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash
})
$stderr = Join-Path $PSScriptRoot 'tmpcheck/restart-retired-stderr.txt'
# Start the refusal script only, with no existing session or process handles.
$psi = New-Object Diagnostics.ProcessStartInfo
$psi.FileName = 'powershell.exe'
$psi.Arguments = '-NoProfile -ExecutionPolicy Bypass -File "' + $entry + '" -KdDir "' + $testDir + '" -KdExe "C:/nonexistent-retired-test/kd.exe" -KdArgs "test sentinel args" -Watch -WatchSeconds 1 -TimeoutSeconds 1'
$psi.UseShellExecute = $false
$psi.CreateNoWindow = $true
$psi.RedirectStandardOutput = $true
$psi.RedirectStandardError = $true
$process = [Diagnostics.Process]::Start($psi)
$stdout = $process.StandardOutput.ReadToEnd()
$diagnostic = $process.StandardError.ReadToEnd()
$process.WaitForExit()
$rc = $process.ExitCode
$process.Dispose()
[IO.File]::WriteAllText($stderr, $diagnostic)
$after = @(Get-ChildItem -LiteralPath $testDir -File -Recurse | Sort-Object FullName | ForEach-Object {
    '{0}|{1}|{2}' -f $_.FullName, $_.LastWriteTimeUtc.Ticks, (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash
})
if ($rc -ne 2) { throw "Expected refusal exit 2; got $rc" }
if (($before -join "`n") -cne ($after -join "`n")) { throw 'Retired restart changed sentinel files' }
if ($diagnostic -notmatch 'REFUSED: kd-restart is retired' -or $diagnostic -notmatch 'kd-start.ps1') { throw 'Missing refusal/guidance' }
# No executable command invocations remain: only parameter defaults, two
# Console.Error method calls, and exit. This rules out hidden process launches.
$tokens = $null; $parseErrors = $null
$ast = [Management.Automation.Language.Parser]::ParseFile($entry, [ref]$tokens, [ref]$parseErrors)
if (@($parseErrors).Count) { throw 'Entrypoint does not parse' }
$commands = @($ast.FindAll({ param($node) $node -is [Management.Automation.Language.CommandAst] }, $true))
if ($commands.Count) { throw ('Unexpected command in refusal entrypoint: ' + $commands[0].Extent.Text) }
Write-Output ('PASS: exit2, parameter compatibility, intact sentinels, refusal guidance, no executable launch/kill/file commands; artifacts=' + $testDir)
