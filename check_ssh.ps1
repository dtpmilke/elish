$ips = @("192.0.2.1", "192.0.2.1", "192.0.2.1", "192.0.2.1", "192.0.2.1", "192.0.2.1", "192.0.2.1", "192.0.2.1", "192.0.2.1", "192.0.2.1", "192.0.2.1", "192.0.2.1", "192.0.2.1", "192.0.2.1")
$found = $false
foreach ($ip in $ips) {
    try {
        $t = New-Object System.Net.Sockets.TcpClient
        $ar = $t.BeginConnect($ip, 22, $null, $null)
        $w = $ar.AsyncWaitHandle.WaitOne(400)
        if ($w -and $t.Connected) {
            Write-Host "FOUND SSH ON $ip"
            $found = $true
            $t.Close()
            break
        }
        $t.Close()
    } catch {}
}
if (-not $found) {
    Write-Host "No SSH port 22 found on known IPs"
}
