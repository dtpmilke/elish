param(
    [Parameter(Mandatory)][ValidateSet('Arm','Remove')][string]$Mode,
    [string]$Entry
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
if ($env:COMPUTERNAME -ne 'EL') { throw 'Unexpected target' }
$description = 'Elish QCDX one-shot KD 20261207-165011'
$backup = 'C:\Users\localuser\Elish-QCDX-bcd-before-20261207-165017.bak'
$expectedHash = '2DD1CBF32E453068879694155DF432168047362565F909CF34E1F76B6F16A289'
if ((Get-FileHash -LiteralPath $backup).Hash -ne $expectedHash) { throw 'Verified backup required' }

function Bcd([string[]]$Arguments) {
    $result = & bcdedit.exe @Arguments
    if ($LASTEXITCODE -ne 0) { throw "BCDEdit failed: $($Arguments[0])" }
    return ($result -join "`n")
}

$inspect = $backup + '.' + [Guid]::NewGuid().ToString('N') + '.inspect'
Copy-Item -LiteralPath $backup -Destination $inspect
try {
    $original = Bcd @('/store',$inspect,'/enum','{bootmgr}','/v')
} finally {
    Remove-Item -LiteralPath $inspect -ErrorAction SilentlyContinue
}
$normal = [regex]::Match($original,'(?im)^default\s+(\{[\da-f-]{36}\})\s*$').Groups[1].Value
if (!$normal) { throw 'Original default loader not found' }

function Check-BootManager {
    $current = Bcd @('/enum','{bootmgr}','/v')
    if ($current -notmatch ('(?im)^default\s+' + [regex]::Escape($normal) + '\s*$')) {
        throw 'Normal default loader changed'
    }
    return $current
}

if ($Mode -eq 'Remove') {
    if ($Entry -notmatch '^\{[\da-f-]{36}\}$' -or $Entry -eq $normal) { throw 'Invalid temporary entry' }
    $item = Bcd @('/enum',$Entry,'/v')
    if ($item -notmatch [regex]::Escape($description)) { throw 'Temporary entry description mismatch' }
    $before = Check-BootManager
    if ($before -match '(?im)^bootsequence\s+([^\n]+)') {
        if ($Matches[1].Trim() -ne $Entry) { throw 'A different boot sequence is pending' }
        Bcd @('/deletevalue','{bootmgr}','bootsequence') | Out-Null
    }
    Bcd @('/delete',$Entry,'/cleanup') | Out-Null
    $after = Check-BootManager
    $all = Bcd @('/enum','osloader','/v')
    if ($after -match '(?im)^bootsequence\s' -or $all -match [regex]::Escape($Entry) -or
        $after -notmatch ('(?im)^displayorder\s+' + [regex]::Escape($normal) + '\s*$')) {
        throw 'Cleanup readback failed'
    }
    "BCD_DEBUG_REMOVED=$Entry"
    return
}

$before = Check-BootManager
if ($before -match '(?im)^bootsequence\s' -or
    $before -notmatch ('(?im)^displayorder\s+' + [regex]::Escape($normal) + '\s*$')) {
    throw 'Unexpected boot list or a sequence is already pending'
}
$loader = Bcd @('/enum',$normal,'/v')
if ($loader -notmatch '(?im)^osdevice\s+partition=C:\s*$' -or
    $loader -notmatch '(?im)^path\s+\\Windows\\system32\\winload\.efi\s*$' -or
    $loader -match '(?im)^debug\s+yes\s*$') { throw 'Unexpected normal Windows loader' }
$driver = (Get-ItemProperty -LiteralPath 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX').ImagePath
$driverPath = $driver.Trim('"').Replace('\SystemRoot',$env:SystemRoot)
if ($driverPath.StartsWith('\??\')) { $driverPath = $driverPath.Substring(4) }
if ($driverPath.StartsWith('System32\')) { $driverPath = Join-Path $env:SystemRoot $driverPath }
if ((Get-FileHash -LiteralPath $driverPath).Hash -ne
    '30D72E11DC727BF30CD55786F6908720338BCEA988383E924CEE0F9B446F26B6') {
    throw 'QCDX differs from the checked breakpoint image'
}
$id = $null
try {
    $copy = Bcd @('/copy',$normal,'/d',$description)
    $id = [regex]::Match($copy,'\{[\da-fA-F-]{36}\}').Value
    if (!$id -or $id -eq $normal) { throw 'Cannot identify copied loader' }
    "BCD_TEMP_CREATED=$id"
    Bcd @('/debug',$id,'on') | Out-Null
    $boot = Check-BootManager
    if ($boot -match [regex]::Escape($id)) { Bcd @('/displayorder',$id,'/remove') | Out-Null }
    $debug = Bcd @('/enum',$id,'/v')
    if ($debug -notmatch '(?im)^debug\s+yes\s*$' -or $debug -notmatch '(?im)^osdevice\s+partition=C:\s*$') {
        throw 'Debug entry readback failed'
    }
    Bcd @('/bootsequence',$id) | Out-Null
    $after = Check-BootManager
    if ($after -notmatch ('(?im)^bootsequence\s+' + [regex]::Escape($id) + '\s*$') -or
        $after -notmatch ('(?im)^displayorder\s+' + [regex]::Escape($normal) + '\s*$')) {
        throw 'Boot sequence readback failed'
    }
    "BCD_ONE_SHOT_ARMED=$id"
} catch {
    if ($id -and $id -ne $normal) {
        & bcdedit.exe /delete $id /cleanup | Out-Host
    }
    throw
}
