$out = & bcdedit.exe /enum all /v 2>&1
$out | Out-File -FilePath "C:\elish\gpu\system_bcd.txt" -Encoding UTF8
Write-Output "bcdedit finished with code $LASTEXITCODE, wrote $($out.Count) lines"
