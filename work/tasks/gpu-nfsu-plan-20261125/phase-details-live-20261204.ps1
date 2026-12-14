$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$dir = 'C:\ProgramData\Microsoft\Windows\WER\ReportQueue\Kernel_141_ff8fa0751690b6628be2f843e2aa26e176e839_00000000_86721bc8-eaca-4122-a3f8-dbeb0420216c'
$file = Join-Path $dir 'Report.wer'
if (Test-Path -LiteralPath $file -PathType Leaf) {
    $time = Select-String -LiteralPath $file -Pattern '^EventTime=(\d+)$'
    if ($time.Matches.Count -eq 1) { "WER_141_EVENT_AT=$([DateTimeOffset]::new([DateTime]::FromFileTimeUtc([long]$time.Matches[0].Groups[1].Value)).ToLocalTime().ToString('o'))" }
    Get-Content -LiteralPath $file | Where-Object { $_ -match '^(EventType|BootId|ReportIdentifier|Sig\[0\]\.Value)=' } | Select-Object -First 10
    Get-ChildItem -LiteralPath $dir -File | Where-Object Extension -eq '.dmp' | Select-Object Name,Length,LastWriteTimeUtc | Format-Table -AutoSize
} else { 'WER_141_REPORT_UNAVAILABLE' }

$game = 'C:\Program Files (x86)\EA GAMES\Need for Speed Underground\Speed.exe'
if (Test-Path -LiteralPath $game -PathType Leaf) {
    $hash=(Get-FileHash -LiteralPath $game).Hash
    "NFSU_EXE_SHA256=$hash"
}
Get-Process -Name Speed,Notepad,Explorer -ErrorAction SilentlyContinue | Select-Object Name,Id,SessionId | Format-Table -AutoSize
