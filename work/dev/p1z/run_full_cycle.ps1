$ErrorActionPreference = 'Continue'
$root = 'C:/elish-pc'
$bash = 'C:/Program Files/Git/bin/bash.exe'
$adb = 'C:/Users/localuser/AppData/Local/Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools/adb.exe'

Write-Output "=== P1Z FULL BOOT CYCLE START $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="

# Step 1: Arm P1Z on tablet via SSH
Write-Output "Step 1: Arming P1Z (Start=3) on tablet..."
try {
    & $bash -lc 'ssh -o StrictHostKeyChecking=no -o HostKeyAlias=192.0.2.1 -o ConnectTimeout=8 -i /c/elish-pc/secrets/elish_ed25519 user@192.0.2.1 powershell -ExecutionPolicy Bypass -File C:/elish/gpu/arm_p1z.ps1' | Write-Output
} catch {
    Write-Output "SSH exited (expected due to shutdown reboot)"
}

Write-Output "Step 2: Waiting for Android reboot (boot_completed=1)..."
$deadline = [DateTime]::UtcNow.AddSeconds(75)
$androidReady = $false
while ([DateTime]::UtcNow -lt $deadline) {
    $state = & $adb -s ELISH_SERIAL get-state 2>$null
    if ($state -eq 'device') {
        $boot = & $adb -s ELISH_SERIAL shell getprop sys.boot_completed 2>$null
        if ($boot.Trim() -eq '1') {
            Write-Output "Android boot_completed=1 confirmed!"
            $androidReady = $true
            break
        }
    }
    Start-Sleep -Seconds 3
}

if (-not $androidReady) {
    throw "FATAL: Android not detected within timeout!"
}

# Step 3: Fastboot Boot Windows with UEFI image
Write-Output "Step 3: Booting Windows via UEFI fastboot (boot-pep12c.sh)..."
& $bash C:/elish-pc/tools/boot/boot-pep12c.sh | Write-Output

# Step 4: Wait for Windows SSH to come online
Write-Output "Step 4: Waiting for Windows SSH (192.0.2.1:22)..."
$deadlineWin = [DateTime]::UtcNow.AddSeconds(90)
$winReady = $false
while ([DateTime]::UtcNow -lt $deadlineWin) {
    try {
        $client = New-Object System.Net.Sockets.TcpClient
        $iar = $client.BeginConnect('192.0.2.1', 22, $null, $null)
        $wh = $iar.AsyncWaitHandle.WaitOne(2000, $false)
        if ($wh -and $client.Connected) {
            $client.Close()
            Write-Output "Windows SSH is online!"
            $winReady = $true
            break
        }
        $client.Close()
    } catch {}
    Start-Sleep -Seconds 3
}

if (-not $winReady) {
    throw "FATAL: Windows SSH not reachable within timeout!"
}

# Step 5: Query Live GPU Status
Write-Output "Step 5: Querying post-boot GPU status..."
Start-Sleep -Seconds 5
& $bash -lc 'ssh -o StrictHostKeyChecking=no -o HostKeyAlias=192.0.2.1 -i /c/elish-pc/secrets/elish_ed25519 user@192.0.2.1 powershell -ExecutionPolicy Bypass -File C:/Users/user/remote_status.ps1' | Write-Output

Write-Output "=== P1Z FULL BOOT CYCLE COMPLETE $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
