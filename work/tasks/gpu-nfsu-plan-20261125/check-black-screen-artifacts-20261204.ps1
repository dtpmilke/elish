$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$path='C:\Games\elish-REDACTED-20261204.etl'
"LOCAL_AT=$([DateTimeOffset]::Now.ToString('o'))"
if (Test-Path -LiteralPath $path -PathType Leaf) {
    $item=Get-Item -LiteralPath $path
    "LAST_ETL_PATH=$($item.FullName) BYTES=$($item.Length) LAST_WRITE_UTC=$($item.LastWriteTimeUtc.ToString('o'))"
    "LAST_ETL_SHA256=$((Get-FileHash -LiteralPath $path).Hash)"
} else { 'LAST_ETL_ABSENT_AT_EXPECTED_PATH' }
Get-ChildItem -LiteralPath 'C:\Games' -Filter 'elish-REDACTED-20261204*' | Select-Object -First 10 Name,Length,LastWriteTimeUtc | ConvertTo-Json -Compress
$since=[DateTimeOffset]::Parse('2026-12-04T19:08:00+04:00').LocalDateTime
foreach ($p in "$env:WINDIR\MEMORY.DMP","$env:WINDIR\Minidump","$env:WINDIR\LiveKernelReports") {
    if (Test-Path -LiteralPath $p) {
        $item=Get-Item -LiteralPath $p
        if ($item.PSIsContainer) { Get-ChildItem -LiteralPath $p -Filter '*.dmp' -Recurse -File -ErrorAction SilentlyContinue | Where-Object LastWriteTime -ge $since | Select-Object -First 15 FullName,Length,LastWriteTimeUtc | ConvertTo-Json -Compress }
        else { $item | Select-Object FullName,Length,LastWriteTimeUtc | ConvertTo-Json -Compress }
    } else { "DUMP_PATH_ABSENT=$p" }
}
'BLACK_SCREEN_ARTIFACT_READ_OK'
