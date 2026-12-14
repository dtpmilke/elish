$ErrorActionPreference = 'Continue'
Write-Output "=== SPEED_THREADS_WAIT ==="
$p = Get-Process -Id 9044 -ErrorAction SilentlyContinue
if ($p) {
    $p.Threads | Select-Object Id, ThreadState, WaitReason, TotalProcessorTime, StartTime | Format-Table -AutoSize | Out-String
}
Write-Output "=== TASKLIST_MODULES ==="
tasklist /fi "PID eq 9044" /m 2>&1 | Out-String

Write-Output "=== WER_2117_D3D9ON12 ==="
$wer = 'C:\ProgramData\Microsoft\Windows\WER\ReportArchive\AppCrash_Speed.exe_7217e1f1ab98839487638aee7f232e6c58e37319_38144c77_48dbe252-ade5-4e17-8b3c-c968a88b3433'
if (Test-Path $wer) {
    Get-ChildItem $wer | Select-Object Name, Length | Format-Table -AutoSize | Out-String
    $rw = Join-Path $wer 'Report.wer'
    if (Test-Path $rw) {
        Get-Content $rw -Encoding Unicode | Select-String -Pattern '^(Sig\[|LoadedModule|NsAppName|AppPath|OsInfo\[0\])' | Select-Object -First 60 | ForEach-Object { $_.Line }
    }
}

Write-Output "=== D3D9ON12_BYTES ==="
$d3d = 'C:\Windows\SysWOW64\d3d9on12.dll'
if (Test-Path $d3d) {
    $vi = (Get-Item $d3d).VersionInfo
    Write-Output ("SYSWOW64_D3D9ON12 VER=" + $vi.FileVersion)
    $b = [IO.File]::ReadAllBytes($d3d)
    $pe = [BitConverter]::ToInt32($b, 0x3c)
    $nsec = [BitConverter]::ToUInt16($b, $pe + 6)
    $opthdr = [BitConverter]::ToUInt16($b, $pe + 0x14)
    $secOff = $pe + 0x18 + $opthdr
    $rva = 0x5e590
    $foff = -1
    for ($i=0; $i -lt $nsec; $i++) {
        $s = $secOff + $i*40
        $va = [BitConverter]::ToUInt32($b, $s + 12)
        $vs = [BitConverter]::ToUInt32($b, $s + 8)
        $rp = [BitConverter]::ToUInt32($b, $s + 20)
        if ($rva -ge $va -and $rva -lt ($va + $vs)) { $foff = $rp + ($rva - $va); break }
    }
    if ($foff -ge 16) {
        $hex = ($b[($foff-16)..($foff+24)] | ForEach-Object { $_.ToString("X2") }) -join ' '
        Write-Output ("D3D9ON12_0x5e590 foff=0x" + $foff.ToString("X") + " bytes=" + $hex)
    }
}

Write-Output "=== MPENGINE_LOCATIONS ==="
Get-ChildItem 'C:\ProgramData\Microsoft\Windows Defender' -Recurse -Filter 'mpengine.dll' -ErrorAction SilentlyContinue | Select-Object FullName, Length, LastWriteTime | Format-Table -AutoSize | Out-String

Write-Output "=== NOTEPAD_AND_NFSU_INSTALL ==="
Get-Process notepad,AutoRun -ErrorAction SilentlyContinue | Select-Object ProcessName, Id, MainWindowTitle | Format-Table -AutoSize | Out-String
Get-ChildItem 'C:\Games\NFSU-install-20261125' -ErrorAction SilentlyContinue | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize | Out-String
