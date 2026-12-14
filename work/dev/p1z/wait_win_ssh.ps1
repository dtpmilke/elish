$deadline = [DateTime]::UtcNow.AddSeconds(60)
while ([DateTime]::UtcNow -lt $deadline) {
    try {
        $c = New-Object System.Net.Sockets.TcpClient
        $iar = $c.BeginConnect('192.0.2.1', 22, $null, $null)
        $wh = $iar.AsyncWaitHandle.WaitOne(1500, $false)
        if ($wh -and $c.Connected) {
            $c.Close()
            Write-Output "WINDOWS_SSH_ONLINE"
            exit 0
        }
        $c.Close()
    } catch {}
    Start-Sleep -Seconds 2
}
Write-Output "TIMEOUT"
exit 1
