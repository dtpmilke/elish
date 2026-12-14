param(
    [ValidateSet('Arm','ClearPending')][string]$Mode = 'Arm',
    [ValidatePattern('^[a-z0-9-]{1,32}$')][string]$BackupTag
)
$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED' -or (Get-CimInstance Win32_Processor).Architecture -ne 12) {
    throw 'Unexpected Windows host or architecture'
}
$bcd = Join-Path $env:SystemRoot 'System32\bcdedit.exe'
$store = 'S:\EFI\Microsoft\Boot\BCD'
$manager = '{9dea862c-5cdd-4e70-acc1-f32b344d4795}'
$normal = '{596fbf81-f006-11ee-9d5e-82c6af99b68e}'
$debug = '{69680f4d-d8d9-11f1-a795-000000005aad}'
$directory = 'C:\ProgramData\Elish-Bcd-Before-20261204'
if ($BackupTag) { $directory += "-$BackupTag" }
$backup = Join-Path $directory 'BCD.before'
$digestFile = Join-Path $directory 'BCD.before.sha256'

function Read-Bcd($Path, $Object) {
    $data = & $bcd /store $Path /enum $Object /v | Out-String
    if ($LASTEXITCODE -ne 0) { throw "Could not read BCD object $Object" }
    $data
}

function Check-Default($Text) {
    if ($Text -notmatch ('(?im)^default\s+' + [regex]::Escape($normal) + '\s*$') -or
        $Text -notmatch '(?im)^device\s+partition=S:\s*$') { throw 'Unexpected normal loader or boot manager volume' }
}

$before = Read-Bcd $store $manager
Check-Default $before
$sequence = '(?im)^bootsequence\s+' + [regex]::Escape($debug) + '[ \t]*\r?\n(?![ \t]+\{)'
if ($Mode -eq 'ClearPending') {
    if ($before -notmatch '(?im)^bootsequence\s') { 'BCD_ALREADY_CONSUMED'; return }
    $digest = (Get-Content -LiteralPath $digestFile -Raw).Trim()
    if ($before -notmatch $sequence -or $digest -notmatch '^[A-F0-9]{64}$' -or
        (Get-FileHash -LiteralPath $backup).Hash -ne $digest) {
        throw 'Pending sequence does not match this validated transaction'
    }
    & $bcd /store $store /deletevalue $manager bootsequence
    if ($LASTEXITCODE -ne 0) { throw 'Could not clear pending debug boot' }
    $after = Read-Bcd $store $manager
    Check-Default $after
    if ($after -match '(?im)^bootsequence\s') { throw 'Debug boot sequence did not clear' }
    'BCD_PENDING_CLEARED'
    return
}

if ($before -match '(?im)^bootsequence\s') { throw 'A boot sequence is already pending' }
$entry = Read-Bcd $store $debug
if ($entry -notmatch '(?im)^device\s+partition=C:\s*$' -or
    $entry -notmatch '(?im)^osdevice\s+partition=C:\s*$' -or
    $entry -notmatch '(?im)^path\s+\\Windows\\system32\\winload\.efi\s*$' -or
    $entry -notmatch '(?im)^systemroot\s+\\Windows\s*$' -or $entry -notmatch '(?im)^debug\s+Yes\s*$') {
    throw 'The Debug entry does not match the verified Windows loader'
}
$clean = & wpr.exe -status | Out-String
if ($LASTEXITCODE -ne 0 -or $clean -notmatch '(?im)^\s*WPR is not recording\s*$' -or
    (Get-Process Notepad,Speed,setup,msiexec -ErrorAction SilentlyContinue)) { throw 'Windows is not ready for restart' }
$normalEntry = Read-Bcd $store $normal
if ($normalEntry -notmatch '(?im)^device\s+partition=C:\s*$' -or
    $normalEntry -notmatch '(?im)^osdevice\s+partition=C:\s*$' -or
    $normalEntry -notmatch '(?im)^path\s+\\Windows\\system32\\winload\.efi\s*$' -or
    $normalEntry -notmatch '(?im)^debug\s+No\s*$') { throw 'The normal loader differs from the inspected Windows loader' }
$before = Read-Bcd $store $manager
Check-Default $before
if ($before -match '(?im)^bootsequence\s') { throw 'A boot sequence appeared during preflight' }
# BCDEdit enumerations can update hive metadata without changing the loader entries.
$expected = (Get-FileHash -LiteralPath $store).Hash
if (Test-Path -LiteralPath $directory) { throw 'The BCD backup directory already exists' }
[void][IO.Directory]::CreateDirectory($directory)
$acl = New-Object System.Security.AccessControl.DirectorySecurity
$acl.SetAccessRuleProtection($true, $false)
foreach ($sid in 'S-1-5-18','S-1-5-32-544') {
    $principal = [Security.Principal.SecurityIdentifier]::new($sid)
    $rule = [Security.AccessControl.FileSystemAccessRule]::new($principal, 'FullControl', 'ContainerInherit,ObjectInherit', 'None', 'Allow')
    $acl.AddAccessRule($rule)
}
[IO.Directory]::SetAccessControl($directory, $acl)
[IO.File]::Copy($store, $backup, $false)
if ((Get-FileHash -LiteralPath $backup).Hash -ne $expected -or (Get-FileHash -LiteralPath $store).Hash -ne $expected) {
    throw 'Backup or source changed, refusing to arm'
}
[IO.File]::WriteAllText($digestFile, $expected, [Text.Encoding]::ASCII)
"BCD_BACKUP_VERIFIED=$backup SHA256=$expected"

& $bcd /store $store /bootsequence $debug
$code = $LASTEXITCODE
$after = Read-Bcd $store $manager
Check-Default $after
if ($code -ne 0 -or $after -notmatch $sequence) { throw "BootSequence verification failed, exit $code" }
if (Get-Command Write-VolumeCache -ErrorAction SilentlyContinue) { Write-VolumeCache -DriveLetter S }
"BCD_ONE_SHOT_ARMED=$debug NORMAL=$normal"
