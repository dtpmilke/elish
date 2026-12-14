& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 C:\elish\pkg\pack-install.ps1))) -Apply *>&1 | Out-String
