# Clean up dgVoodoo d3d9.dll and restore clean 2560x1600 device.cfg
Remove-Item "C:\Games\FlatOut 2\d3d9.dll" -Force -ErrorAction SilentlyContinue
Remove-Item "C:\Games\FlatOut 2\dgVoodoo.conf" -Force -ErrorAction SilentlyContinue
if (Test-Path "C:\Games\FlatOut 2\Savegame\device.cfg.bak2560") {
    Copy-Item "C:\Games\FlatOut 2\Savegame\device.cfg.bak2560" "C:\Games\FlatOut 2\Savegame\device.cfg" -Force
}

# Search ARM64 emulation layer names in apphelp.dll / aclayers.dll / shell32.dll.mui or registry
$dlls = @("C:\Windows\System32\apphelp.dll", "C:\Windows\System32\shimeng.dll", "C:\Windows\SysWOW64\xtajit.dll", "C:\Windows\System32\xtajit64.dll")
foreach ($d in $dlls) {
    if (Test-Path $d) {
        Write-Output "=== Found $d ==="
        $bytes = [IO.File]::ReadAllBytes($d)
        $text = [Text.Encoding]::Unicode.GetString($bytes)
        [regex]::Matches($text, "[A-Za-z0-9_]*(?:XTA|ARM64|Prism|Strict|Memory|Cache|ForceSingle)[A-Za-z0-9_]*") |
            ForEach-Object { $_.Value } | Sort-Object -Unique | Select-Object -First 40
    }
}
