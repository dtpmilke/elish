$keywords = @('QCDX', 'BasicDisplay', 'Display', 'DxgKrnl', 'graphics', 'video', 'elishgpu')
Get-WinEvent -Path "work\System_session2.evtx" | Where-Object { 
    $msg = $_.Message
    $prov = $_.ProviderName
    $found = $false
    foreach ($k in $keywords) {
        if ($prov -match $k -or $msg -match $k) {
            $found = $true; break
        }
    }
    $found
} | Select-Object -First 30 TimeCreated, ProviderName, Id, LevelDisplayName, Message | Format-Table -Wrap
