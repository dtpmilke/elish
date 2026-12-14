$crashDir = "C:\Users\user\AppData\Local\Microsoft\Edge\User Data\Crashpad\reports"
if (Test-Path $crashDir) {
    Get-ChildItem $crashDir | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize | Out-String | Write-Host
} else {
    Write-Host "No crash reports folder"
}

# Check Windows Error Reporting
$wer = "C:\ProgramData\Microsoft\Windows\WER\ReportArchive"
if (Test-Path $wer) {
    Get-ChildItem $wer -Recurse -Filter "*.dmp" -ErrorAction SilentlyContinue | 
        Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize | Out-String | Write-Host
}
