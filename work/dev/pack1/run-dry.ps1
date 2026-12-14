& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 C:\elish\pkg\pack-install.ps1))) *>&1 | Out-String
