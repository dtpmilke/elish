$ip = '192.0.2.1'
$port = 22
$t0 = [DateTime]::UtcNow
Write-Output "Waiting for Windows SSH (${ip}:${port})..."
while (([DateTime]::UtcNow - $t0).TotalSeconds -lt 45) {
    try {
        $c = New-Object System.Net.Sockets.TcpClient
        $iar = $c.BeginConnect($ip, $port, $null, $null)
        $wh = $iar.AsyncWaitHandle.WaitOne(1500, $false)
        if ($wh -and $c.Connected) {
            $c.Close()
            Write-Output "SUCCESS: Windows SSH is online!"
            exit 0
        }
        $c.Close()
    } catch {}
    Start-Sleep -Seconds 2
}
Write-Output "TIMEOUT: SSH not yet online."
exit 1
