bcdedit /enum {current}
Write-Output "--- BOOTMGR ---"
bcdedit /enum {bootmgr}
Write-Output "--- DBGSETTINGS ---"
bcdedit /dbgsettings
