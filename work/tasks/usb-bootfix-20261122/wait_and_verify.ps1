param(
    [int]$TimeoutSec = 180,
    [int]$StabilityWaitSec = 90,
    [string]$DiagScript = "C:\elish-pc\work\tasks\usb-bootfix-20261122\live_diag_step2.ps1"
)

$ErrorActionPreference = 'Continue'
$adb = "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"
$taskDir = "C:\elish-pc\work\tasks\usb-bootfix-20261122"
$remotePs = "C:\elish-pc\tools\remote-ps.ps1"
$knownHosts = "C:/elish-pc/secrets/known_hosts.elish"
$sshKey = "C:/elish-pc/secrets/elish_ed25519"

function Test-TcpPort([string]$Ip, [int]$Port = 22, [int]$TimeoutMs = 700) {
    $client = New-Object System.Net.Sockets.TcpClient
    try {
        $iar = $client.BeginConnect($Ip, $Port, $null, $null)
        if ($iar.AsyncWaitHandle.WaitOne($TimeoutMs, $false)) {
            $client.EndConnect($iar)
            return $true
        }
        return $false
    } catch {
        return $false
    } finally {
        $client.Close()
    }
}

function Invoke-SubnetSweep200_220 {
    try {
        $tasks = 200..220 | ForEach-Object {
            $ip = "192.0.1.$_"
            $p = New-Object System.Net.NetworkInformation.Ping
            $p.SendPingAsync($ip, 300)
        }
        [System.Threading.Tasks.Task]::WaitAll($tasks) | Out-Null
    } catch {}
}

function Get-CandidateIps([bool]$DoSweep) {
    if ($DoSweep) { Invoke-SubnetSweep200_220 }
    $list = New-Object System.Collections.Generic.List[string]
    try {
        $arpLines = (& arp -a) | Out-String
        foreach ($line in ($arpLines -split "`r?`n")) {
            if ($line -match '(\d+\.\d+\.\d+\.\d+)\s+02:00:00:00:00:00') {
                $ip = $matches[1]
                if (-not $list.Contains($ip)) { $list.Add($ip) }
            }
        }
    } catch {}
    foreach ($ip in @('192.0.2.1', '192.0.2.1', '192.0.2.1')) {
        if (-not $list.Contains($ip)) { $list.Add($ip) }
    }
    return $list
}

$sw = [System.Diagnostics.Stopwatch]::StartNew()
$foundIp = $null
$loopIdx = 0
Write-Host "Waiting up to ${TimeoutSec}s for Windows SSH (MAC 02:00:00:00:00:00 / .205-.207)..."

while ($sw.Elapsed.TotalSeconds -lt $TimeoutSec) {
    $elapsed = [int]$sw.Elapsed.TotalSeconds
    if ($elapsed -ge 20) {
        $st = (& $adb -s ELISH_SERIAL get-state 2>$null | Out-String).Trim()
        if ($st -eq 'device') {
            Write-Host "BACK_IN_ANDROID at t=${elapsed}s"
            exit 2
        }
    }

    $doSweep = ($loopIdx -gt 0 -and ($loopIdx % 3 -eq 0))
    $cands = Get-CandidateIps -DoSweep $doSweep
    foreach ($ip in $cands) {
        if (Test-TcpPort -Ip $ip -Port 22 -TimeoutMs 600) {
            $probe = (& ssh -o BatchMode=yes -o ConnectTimeout=5 -o StrictHostKeyChecking=no -o HostKeyAlias=192.0.2.1 -o "UserKnownHostsFile=$knownHosts" -i $sshKey "user@$ip" "echo SSH_OK" 2>$null | Out-String).Trim()
            if ($probe -match 'SSH_OK') {
                $foundIp = $ip
                Write-Host "SSH_UP ip=$foundIp elapsed=${elapsed}s"
                break
            }
        }
    }
    if ($foundIp) { break }
    $loopIdx++
    Start-Sleep -Seconds 5
}

if (-not $foundIp) {
    Write-Host "SSH_TIMEOUT after ${TimeoutSec}s"
    $st = (& $adb -s ELISH_SERIAL get-state 2>$null | Out-String).Trim()
    Write-Host "Final ADB state: $st"
    exit 1
}

Write-Host "=== Initial verification on $foundIp ($DiagScript) ==="
& powershell -NoProfile -ExecutionPolicy Bypass -File $remotePs -ScriptPath $DiagScript -Address $foundIp
$rc1 = $LASTEXITCODE
Write-Host "Initial verify exit code: $rc1"

Write-Host "=== Waiting ${StabilityWaitSec}s for stability check ==="
$waitSw = [System.Diagnostics.Stopwatch]::StartNew()
while ($waitSw.Elapsed.TotalSeconds -lt $StabilityWaitSec) {
    Start-Sleep -Seconds 15
    $wElapsed = [int]$waitSw.Elapsed.TotalSeconds
    $st = (& $adb -s ELISH_SERIAL get-state 2>$null | Out-String).Trim()
    if ($st -eq 'device') {
        Write-Host "BACK_IN_ANDROID during stability wait at +${wElapsed}s!"
        exit 2
    }
    Write-Host "...still up (+${wElapsed}s / ${StabilityWaitSec}s)"
}

Write-Host "=== Re-checking uptime on $foundIp ==="
& powershell -NoProfile -ExecutionPolicy Bypass -File $remotePs -ScriptPath "$taskDir\check_uptime.ps1" -Address $foundIp
$rc2 = $LASTEXITCODE
Write-Host "Stability check exit code: $rc2"
if ($rc1 -ne 0 -or $rc2 -ne 0) {
    exit 3
}
Write-Host "ALL_WAIT_AND_VERIFY_OK"
exit 0
