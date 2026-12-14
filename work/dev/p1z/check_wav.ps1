$wav = Get-ChildItem "C:\Windows\Media\*.wav" | Select-Object -First 3
foreach ($w in $wav) {
    Write-Output "WAV: $($w.Name) ($($w.Length) bytes)"
}
