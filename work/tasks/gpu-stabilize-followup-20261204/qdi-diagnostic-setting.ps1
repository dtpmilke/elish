param(
    [Parameter(Mandatory)][ValidateSet('Enable','Restore')][string]$Action,
    [Parameter(Mandatory)][long]$ExpectedBootRecord
)
$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED' -or (Get-CimInstance Win32_Processor).Architecture -ne 12) {
    throw 'Unexpected host or architecture'
}
$record = (Get-WinEvent -FilterHashtable @{ LogName='System'; ProviderName='Microsoft-Windows-Kernel-General'; Id=12 } -MaxEvents 1).RecordId
if ($record -ne $ExpectedBootRecord) { throw 'Unexpected Windows boot record' }
$path = 'SOFTWARE\QCOM\Drivers\DxKMD'
$name = 'EvtLogQdiMask'
$mask = [long]0x0023fec38ff06700
$backup = Join-Path $PSScriptRoot 'qdi-before.json'
$registry = [Microsoft.Win32.RegistryKey]::OpenBaseKey('LocalMachine', 'Registry64')
$parent = $null
try {
    $parent = $registry.OpenSubKey($path, $true)
    if (!$parent) { throw 'DxKMD key is unavailable' }
    $graphics = $parent.OpenSubKey('GRAPHICS', $false)
    try {
        if (!$graphics -or $graphics.GetValue('EnableSystemCache') -ne 1 -or
            $graphics.GetValueKind('EnableSystemCache') -ne 'DWord' -or
            $graphics.GetValue('FlushTLBOnEverySubmit') -ne 1 -or
            $graphics.GetValueKind('FlushTLBOnEverySubmit') -ne 'DWord') { throw 'Unexpected GPU baseline' }
    } finally { if ($graphics) { $graphics.Dispose() } }

    $child = 'Miniport'
    if ($Action -eq 'Enable') {
        if ($child -in $parent.GetSubKeyNames()) { throw 'The expected absent Miniport key is present' }
        $state = [ordered]@{ Host=$env:COMPUTERNAME; BootRecord=$record; Path="$path\$child"; Name=$name; Baseline='KeyAbsent'; Mask=$mask }
        $bytes = [Text.Encoding]::UTF8.GetBytes(($state | ConvertTo-Json -Compress))
        $stream = [IO.File]::Open($backup, 'CreateNew', 'Write', 'Read')
        try { $stream.Write($bytes,0,$bytes.Length); $stream.Flush($true) } finally { $stream.Dispose() }
        $key = $parent.CreateSubKey($child, $true)
        $empty = $false
        try {
            if ($key.ValueCount -or $key.SubKeyCount) { throw 'Miniport changed concurrently' }
            $key.SetValue($name, $mask, 'QWord')
            $key.Flush()
            if ($key.GetValueKind($name) -ne 'QWord' -or $key.GetValue($name) -ne $mask) { throw 'QDI mask readback mismatch' }
        } catch {
            if ($name -in $key.GetValueNames() -and $key.GetValueKind($name) -eq 'QWord' -and $key.GetValue($name) -eq $mask) {
                $key.DeleteValue($name, $true)
                $key.Flush()
            }
            $empty = !$key.ValueCount -and !$key.SubKeyCount
            throw
        } finally {
            $key.Dispose()
            if ($empty) { $parent.DeleteSubKey($child, $true); $parent.Flush() }
        }
        'QDI_MASK_ENABLED BOOT_RECORD={0} MASK=0x{1:x16}' -f $record,$mask
    } else {
        $saved = Get-Content -LiteralPath $backup -Raw | ConvertFrom-Json
        if ($saved.Host -ne $env:COMPUTERNAME -or $saved.Path -ne "$path\$child" -or $saved.Name -ne $name -or
            $saved.Baseline -ne 'KeyAbsent' -or $saved.Mask -ne $mask) { throw 'QDI rollback baseline mismatch' }
        $key = $parent.OpenSubKey($child, $true)
        if ($key) {
            try {
                if ($name -in $key.GetValueNames()) {
                    if ($key.GetValueKind($name) -ne 'QWord' -or $key.GetValue($name) -ne $mask) { throw 'QDI mask changed by another actor' }
                    $key.DeleteValue($name, $true)
                }
                $key.Flush()
                $empty = !$key.ValueCount -and !$key.SubKeyCount
            } finally { $key.Dispose() }
            if ($empty) { $parent.DeleteSubKey($child, $true) }
        }
        if ($child -in $parent.GetSubKeyNames()) { throw 'Concurrent Miniport data preserved after QDI mask removal' }
        $parent.Flush()
        'QDI_MASK_RESTORED BOOT_RECORD={0} STATE=KeyAbsent' -f $record
    }
} finally {
    if ($parent) { $parent.Dispose() }
    $registry.Dispose()
}
