$sshKey = "C:\elish-pc\secrets\elish_ed25519"
$ips = @("192.0.2.1", "192.0.2.1", "192.0.2.1")

for ($i = 1; $i -le 20; $i++) {
    Write-Host "Check $i / 20 ($(Get-Date -Format 'HH:mm:ss'))..."
    foreach ($ip in $ips) {
        $ping = Test-Connection -ComputerName $ip -Count 1 -Quiet -TimeoutSeconds 1
        if ($ping) {
            Write-Host "PING_OK: $ip"
            $out = & ssh -i $sshKey -o StrictHostKeyChecking=no -o ConnectTimeout=2 user@$ip "whoami" 2>&1
            Write-Host "SSH result: $out"
            if ($LASTEXITCODE -eq 0) {
                Write-Host "WIN_ONLINE_OK: $ip"
                exit 0
            }
        }
    }
    Start-Sleep -Seconds 3
}
Write-Host "CHECK_TIMEOUT"
