$ErrorActionPreference = 'Continue'
$bcd = "S:\EFI\Microsoft\Boot\BCD"
$bakdir = "C:\elish\gpu\backup\p1b-20261108"
$bak = Join-Path $bakdir "BCD-before-rearm-20261108.bin"
$GUID = "{69680f4d-d8d9-11f1-a795-000000005aad}"

Write-Output "=== backup current BCD ==="
if (-not (Test-Path $bakdir)) { New-Item -ItemType Directory -Path $bakdir -Force | Out-Null }
Copy-Item -LiteralPath $bcd -Destination $bak -Force
Write-Output ("  backup -> " + $bak + " (" + (Get-Item $bak).Length + " bytes)")

Write-Output "=== set bootsequence ==="
$out = & bcdedit.exe /store $bcd /bootsequence $GUID 2>&1
$rc = $LASTEXITCODE
$out | ForEach-Object { Write-Output ("  " + $_) }
Write-Output ("  rc=" + $rc)

Write-Output "=== verify {bootmgr} ==="
& bcdedit.exe /store $bcd /enum "{bootmgr}" 2>&1 | ForEach-Object { Write-Output ("  " + $_) }

Write-Output ("=== DONE rc=" + $rc + " ===")
