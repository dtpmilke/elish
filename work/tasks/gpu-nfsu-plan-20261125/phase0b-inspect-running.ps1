$ErrorActionPreference = 'Continue'
Write-Output "=== SPEED_PROC ==="
$p = Get-Process -Id 9044 -ErrorAction SilentlyContinue
if ($p) {
    Write-Output ("PID=" + $p.Id + " NAME=" + $p.ProcessName + " START=" + $p.StartTime.ToString("o") + " CPU=" + $p.CPU + " WS_MB=" + [math]::Round($p.WorkingSet64/1MB,1) + " RESPONDING=" + $p.Responding + " TITLE=" + $p.MainWindowTitle)
    try {
        $mods = $p.Modules | ForEach-Object { "$($_.ModuleName) ($($_.FileVersionInfo.FileVersion))" }
        Write-Output ("MODULES=" + ($mods -join '; '))
    } catch {
        Write-Output ("MOD_ERR=" + $_.Exception.Message)
    }
} else {
    Write-Output "PID_9044_NOT_FOUND"
    Get-Process Speed -ErrorAction SilentlyContinue | Select-Object Id, StartTime, CPU, Responding, MainWindowTitle
}

Write-Output "=== NFSU_DATA_TIMESTAMPS ==="
$nfsu = 'C:\Program Files (x86)\EA GAMES\Need for Speed Underground'
foreach ($rel in @('Global\GlobalA.bun','Global\GlobalB.bun','Global\InGameA.bun','Global\InGameB.bun','Languages\English.bin','FrontEnd\FrontEnd.lzc')) {
    $fp = Join-Path $nfsu $rel
    if (Test-Path $fp) {
        $fi = Get-Item $fp
        Write-Output ("FILE $rel LEN=$($fi.Length) MTIME=$($fi.LastWriteTime.ToString('o'))")
    }
}
Get-ChildItem $nfsu -Recurse -File -ErrorAction SilentlyContinue | Where-Object { $_.LastWriteTime.Year -ge 2004 -and $_.DirectoryName -notmatch 'scripts$' } | Select-Object FullName, Length, LastWriteTime | Format-Table -AutoSize | Out-String

Write-Output "=== NFSU_RECENT_EVENTS ==="
Get-WinEvent -FilterHashtable @{LogName='Application'; StartTime=(Get-Date).AddMinutes(-60)} -ErrorAction SilentlyContinue | Where-Object { $_.Message -match 'Speed\.exe' } | Select-Object -First 6 TimeCreated, Id, Message | Format-List | Out-String

Write-Output "=== MPENGINE_CRASH_BYTES ==="
$mpdll = 'C:\ProgramData\Microsoft\Windows Defender\Platform\4.18.26100.4-0\mpengine.dll'
if (Test-Path $mpdll) {
    $fs = [IO.File]::OpenRead($mpdll)
    try {
        $br = New-Object IO.BinaryReader($fs)
        $fs.Position = 0x3c; $pe = $br.ReadInt32()
        $fs.Position = $pe + 6; $nsec = $br.ReadUInt16()
        $fs.Position = $pe + 0x14; $opthdr = $br.ReadUInt16()
        $secOff = $pe + 0x18 + $opthdr
        $rva = 0xa9c4c0
        $foff = -1
        for ($i=0; $i -lt $nsec; $i++) {
            $fs.Position = $secOff + $i*40 + 8
            $vs = $br.ReadUInt32(); $va = $br.ReadUInt32(); $rs = $br.ReadUInt32(); $rp = $br.ReadUInt32()
            if ($rva -ge $va -and $rva -lt ($va + $vs)) { $foff = $rp + ($rva - $va); break }
        }
        if ($foff -ge 16) {
            $fs.Position = $foff - 16
            $b = $br.ReadBytes(48)
            Write-Output ("MPENGINE_RVA_0xa9c4c0 foff=0x" + $foff.ToString("X") + " bytes(-16..+32)=" + (($b | ForEach-Object { $_.ToString("X2") }) -join ' '))
        }
    } finally { $fs.Dispose() }
}

Write-Output "=== ELISH_PREWARM_AND_CLEANUP_CHECK ==="
Get-Content 'C:\elish\elish_prewarm.ps1' -ErrorAction SilentlyContinue | Select-Object -First 5
Get-ChildItem 'C:\Games' -Directory | Select-Object Name, LastWriteTime | Format-Table -AutoSize | Out-String
