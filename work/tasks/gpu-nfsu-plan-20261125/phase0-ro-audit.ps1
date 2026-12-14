$ErrorActionPreference = 'Continue'
Write-Output ("HOST=" + $env:COMPUTERNAME + " OS=" + [Environment]::OSVersion.VersionString + " TIME=" + (Get-Date -Format o))
$uptime = (Get-Date) - (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
Write-Output ("BOOT_LAST=" + (Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToString("o") + " UPTIME_MIN=" + [math]::Round($uptime.TotalMinutes,1))

Write-Output "=== QCDX_AND_GUARDS ==="
$svc = Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'"
$file = ($svc.PathName.Trim('"') -replace '^\\SystemRoot',$env:SystemRoot) -replace '^\\\?\?\\',''
if ($file -match '^System32\\') { $file = Join-Path $env:SystemRoot $file }
Write-Output ("QCDX_STATE=" + $svc.State + " SHA256=" + (Get-FileHash -Algorithm SHA256 -LiteralPath $file).Hash)
$batReg = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\elishbat' -ErrorAction SilentlyContinue
Write-Output ("ELISHBAT_GUARD=" + $batReg.Guard + " QCDX_START=" + (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX').Start)

Write-Output "=== GPU_REGISTRY_FULL ==="
$regPaths = @(
    'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers',
    'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\Scheduler',
    'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\MemoryManager',
    'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\Power',
    'HKLM:\SOFTWARE\Microsoft\DirectX',
    'HKLM:\SOFTWARE\Microsoft\Windows\Dwm',
    'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD',
    'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\DCVS',
    'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\DISPLAY',
    'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS',
    'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS\GRAPHICS_FREQ_CONTROL',
    'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0002',
    'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0003',
    'HKLM:\SOFTWARE\Khronos\Vulkan\Drivers',
    'HKLM:\SOFTWARE\WOW6432Node\Khronos\Vulkan\Drivers',
    'HKLM:\SOFTWARE\Policies\Microsoft\Edge',
    'HKLM:\SOFTWARE\Policies\Microsoft\Edge\ExtensionInstallForcelist'
)
foreach ($rp in $regPaths) {
    if (Test-Path $rp) {
        $props = Get-ItemProperty $rp
        $names = $props.PSObject.Properties | Where-Object { $_.Name -notmatch '^PS(Path|ParentPath|ChildName|Drive|Provider)$' }
        $pairs = ($names | ForEach-Object { "$($_.Name)=$($_.Value)" }) -join '; '
        Write-Output ("REG $rp => $pairs")
    } else {
        Write-Output ("REG $rp => [MISSING]")
    }
}

Write-Output "=== SCHEDULED_TASKS_ELISH ==="
schtasks /query /fo LIST | Select-String -Pattern "elish|WiFiRetry" -Context 0,3 | ForEach-Object { $_.ToString() }

Write-Output "=== OPEN_INTERACTIVE_PROCS ==="
Get-Process notepad,AutoRun,Speed,explorer,msedge,MsMpEng -ErrorAction SilentlyContinue | Select-Object ProcessName, Id, MainWindowTitle | Format-Table -AutoSize | Out-String

Write-Output "=== DEFENDER_WER_DETAILS ==="
$werDirs = Get-ChildItem 'C:\ProgramData\Microsoft\Windows\WER\ReportArchive','C:\ProgramData\Microsoft\Windows\WER\ReportQueue' -Directory -Filter 'AppCrash_MsMpEng.exe_*' -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 2
foreach ($d in $werDirs) {
    Write-Output ("WER_DIR=" + $d.FullName + " TIME=" + $d.LastWriteTime.ToString("o"))
    $rw = Join-Path $d.FullName 'Report.wer'
    if (Test-Path $rw) {
        Get-Content $rw -Encoding Unicode -ErrorAction SilentlyContinue | Select-String -Pattern '^(Sig\[|NsAppName|AppPath|LoadedModule\[0\]|LoadedModule\[1\]|EventType|FriendlyEventName)' | Select-Object -First 35 | ForEach-Object { $_.Line }
    }
}
$mp = Get-Item 'C:\ProgramData\Microsoft\Windows Defender\Platform\*\MsMpEng.exe' -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if ($mp) {
    Write-Output ("MP_EXE=" + $mp.FullName + " VER=" + $mp.VersionInfo.FileVersion + " ARCH=" + [BitConverter]::ToUInt16([IO.File]::ReadAllBytes($mp.FullName), [BitConverter]::ToInt32([IO.File]::ReadAllBytes($mp.FullName), 0x3c)+4).ToString("X4"))
}

Write-Output "=== NFSU_STATE ==="
$nfsuDir = 'C:\Program Files (x86)\EA GAMES\Need for Speed Underground'
Write-Output ("NFSU_DIR_EXISTS=" + (Test-Path $nfsuDir))
if (Test-Path $nfsuDir) {
    Get-ChildItem $nfsuDir -File | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize | Out-String
    $scDir = Join-Path $nfsuDir 'scripts'
    if (Test-Path $scDir) {
        Get-ChildItem $scDir -File | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize | Out-String
    }
    Write-Output "SUBDIRS_COUNTS:"
    Get-ChildItem $nfsuDir -Directory | ForEach-Object {
        $cnt = (Get-ChildItem $_.FullName -Recurse -File -ErrorAction SilentlyContinue).Count
        Write-Output ("  $($_.Name): $cnt files")
    }
    $exePath = Join-Path $nfsuDir 'Speed.exe'
    if (Test-Path $exePath) {
        $bytes = [IO.File]::ReadAllBytes($exePath)
        $pe = [BitConverter]::ToInt32($bytes, 0x3c)
        $ts = [BitConverter]::ToUInt32($bytes, $pe + 8)
        $ep = [BitConverter]::ToUInt32($bytes, $pe + 0x28)
        $nsec = [BitConverter]::ToUInt16($bytes, $pe + 6)
        $opthdr = [BitConverter]::ToUInt16($bytes, $pe + 0x14)
        $secOff = $pe + 0x18 + $opthdr
        $rvaTarget = 0x82c7
        $fileOff = -1
        for ($i = 0; $i -lt $nsec; $i++) {
            $s = $secOff + $i * 40
            $sname = [Text.Encoding]::ASCII.GetString($bytes, $s, 8).TrimEnd("`0")
            $vsize = [BitConverter]::ToUInt32($bytes, $s + 8)
            $vaddr = [BitConverter]::ToUInt32($bytes, $s + 12)
            $rsize = [BitConverter]::ToUInt32($bytes, $s + 16)
            $rptr  = [BitConverter]::ToUInt32($bytes, $s + 20)
            Write-Output ("SEC $sname VA=0x$($vaddr.ToString('X')) VS=0x$($vsize.ToString('X')) RAW=0x$($rptr.ToString('X')) RS=0x$($rsize.ToString('X'))")
            if ($rvaTarget -ge $vaddr -and $rvaTarget -lt ($vaddr + $vsize)) {
                $fileOff = $rptr + ($rvaTarget - $vaddr)
            }
        }
        Write-Output ("SPEED_SHA256=" + (Get-FileHash -Algorithm SHA256 -LiteralPath $exePath).Hash + " TS=0x" + $ts.ToString("X8") + " EP=0x" + $ep.ToString("X8"))
        if ($fileOff -ge 32 -and ($fileOff + 32) -lt $bytes.Length) {
            $slice = ($bytes[($fileOff-16)..($fileOff+24)] | ForEach-Object { $_.ToString("X2") }) -join ' '
            Write-Output ("BYTES_AT_RVA_0x82c7 (fileOff=0x$($fileOff.ToString('X')) -16..+24): $slice")
        }
    }
    $vs = Join-Path $env:LOCALAPPDATA 'VirtualStore\Program Files (x86)\EA GAMES\Need for Speed Underground'
    Write-Output ("VIRTUALSTORE_EXISTS=" + (Test-Path $vs))
    Write-Output ("ACL=" + ((icacls $nfsuDir) -join ' | '))
}

Write-Output "=== KIT_AND_STAGING ==="
$kitDir = 'C:\Games\Need for Speed - Underground (USA) (En,Fr,De,Es,It,Nl,Sv,Zh,Ko)'
if (Test-Path $kitDir) {
    Get-ChildItem $kitDir -Recurse -File -Exclude '*Serial*','*serial*' | Select-Object FullName, Length | Format-Table -AutoSize | Out-String
}
$patchExe = Get-ChildItem $kitDir -Recurse -Filter 'US_PATCH_4.exe' -ErrorAction SilentlyContinue | Select-Object -First 1
if ($patchExe) {
    $sig = Get-AuthenticodeSignature $patchExe.FullName
    Write-Output ("PATCH_FOUND=" + $patchExe.FullName + " SHA256=" + (Get-FileHash -Algorithm SHA256 -LiteralPath $patchExe.FullName).Hash + " SIG=" + $sig.Status)
}
Write-Output ("VOLUMES_EF=" + ((Get-Volume | Where-Object { $_.DriveLetter -in 'E','F' } | ForEach-Object { "$($_.DriveLetter):$($_.FileSystemLabel):$($_.DriveType)" }) -join ', '))
Write-Output ("TEMP_INSTALL_DIR=" + (Test-Path 'C:\Games\NFSU-install-20261125'))
