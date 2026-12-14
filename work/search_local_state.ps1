# search_local_state.ps1
$lsPath = "C:\Users\user\AppData\Local\Microsoft\Edge\User Data\Local State"
if (Test-Path $lsPath) {
    $raw = Get-Content $lsPath -Raw
    $raw | Select-String -Pattern 'crash|gpu|disabled|hardware_acceleration' -AllMatches | 
        ForEach-Object { $_.Matches } | Select-Object -First 20 -ExpandProperty Value
}
