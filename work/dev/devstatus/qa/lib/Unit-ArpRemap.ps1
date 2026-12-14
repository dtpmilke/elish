# Helper for QA unit test: ARP MAC->IP remap must set windows.ip_source='arp'.
# Dot-sources devstatus.ps1 and shadows Resolve-ToolPath / Invoke-ReadonlyCommand
# so the test is fully synthetic (no real arp/ping). Prints one JSON object.
param([string]$ScriptPath = '')
$ErrorActionPreference = 'Stop'
. $ScriptPath

function Resolve-ToolPath {
    param([string]$Explicit = '', [string]$Name = '', [string[]]$Preferred = @())
    if ($Name -eq 'arp') { return 'C:\fake\arp.exe' }
    if ($Name -eq 'ping') { return 'C:\fake\ping.exe' }
    return ''
}

function Invoke-ReadonlyCommand {
    param([string]$FilePath = '', [string]$Arguments = '', [int]$TimeoutMs = 3000)
    $res = [pscustomobject]@{
        exit_code = 0
        timed_out = $false
        ms = 1
        stdout = ''
        stderr = ''
        raw_stdout = ''
        raw_stderr = ''
    }
    if ($Arguments -match '^\s*-a\s*$') {
        # Only the test MAC at a DIFFERENT IP; no 192.0.2.1 line on purpose.
        $res.raw_stdout = "`r`nInterface: 192.0.2.1 --- 0x18`r`n  192.0.2.99           02:00:00:00:00:00     dynamic`r`n"
        return $res
    }
    if ($Arguments -match 'ping') {
        $res.raw_stdout = "Reply from 192.0.2.99: bytes=32 time=1ms TTL=64`r`n"
        return $res
    }
    return $res
}

$result = Get-WindowsEvidence -Ip '192.0.2.1' -Mac '02:00:00:00:00:00' -SshExe '' -PingTimeoutMs 500 -TcpTimeoutMs 200 -SshTimeoutMs 500
$result | ConvertTo-Json -Compress -Depth 5
