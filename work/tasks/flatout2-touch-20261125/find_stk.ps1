$ErrorActionPreference = 'Continue'
$roots = @('C:\Games\SuperTuxKart', 'C:\Program Files', 'C:\Program Files (x86)', 'C:\Program Files (Arm)', 'C:\Users\user\AppData\Local')
foreach ($r in $roots) {
    if (Test-Path $r) {
        Get-ChildItem -Path $r -Filter '*supertuxkart*.exe' -Recurse -Depth 3 -ErrorAction SilentlyContinue | ForEach-Object {
            $fs = [System.IO.File]::OpenRead($_.FullName)
            $br = New-Object System.IO.BinaryReader($fs)
            $fs.Position = 0x3C; $peOff = $br.ReadInt32()
            $fs.Position = $peOff + 4; $mach = $br.ReadUInt16()
            $fs.Close()
            Write-Output ("FOUND: {0} Size={1} Machine=0x{2:X4}" -f $_.FullName, $_.Length, $mach)
        }
    }
}
Get-ChildItem 'C:\ProgramData\Microsoft\Windows\Start Menu\Programs' -Recurse -Filter '*SuperTuxKart*' -ErrorAction SilentlyContinue | Select-Object FullName
Get-ChildItem 'C:\Users\user\Desktop' -Filter '*SuperTux*' -ErrorAction SilentlyContinue | Select-Object FullName
