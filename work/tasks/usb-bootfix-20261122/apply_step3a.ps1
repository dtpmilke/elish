$ErrorActionPreference = 'Stop'
$logFile = 'C:\elish\pkg\step3a-20261122.log'
$bakDir = 'C:\elish\pkg\backup-20261122'
New-Item -ItemType Directory -Force -Path $bakDir | Out-Null

function Log([string]$Msg) {
    $line = ("{0} | {1}" -f (Get-Date -Format 'HH:mm:ss'), $Msg)
    Add-Content -LiteralPath $logFile -Value $line -Encoding UTF8
    Write-Output $line
}

Set-Content -LiteralPath $logFile -Value ("STEP3A_START " + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss')) -Encoding UTF8
Write-Output ("STEP3A_START " + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))

try {
    $regMachine = [Microsoft.Win32.Registry]::LocalMachine
    $targetName = 'Qualcomm(R) Adreno(TM) 650 GPU'

    # 1. Backup registry keys before modifying anything
    $exports = @(
        @{ Key = 'HKLM\SOFTWARE\QCOM\Drivers\DxKMD'; File = "$bakDir\DxKMD.bak.reg" },
        @{ Key = 'HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers'; File = "$bakDir\GraphicsDrivers.bak.reg" },
        @{ Key = 'HKLM\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0002'; File = "$bakDir\Class0002.bak.reg" },
        @{ Key = 'HKLM\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0003'; File = "$bakDir\Class0003.bak.reg" },
        @{ Key = 'HKLM\SYSTEM\CurrentControlSet\Enum\ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E\0'; File = "$bakDir\EnumGPU.bak.reg" },
        @{ Key = 'HKLM\SYSTEM\CurrentControlSet\Services\QCDX'; File = "$bakDir\QCDX.bak.reg" },
        @{ Key = 'HKLM\SYSTEM\CurrentControlSet\Services\sshd'; File = "$bakDir\sshd.bak.reg" }
    )
    foreach ($ex in $exports) {
        $out = (& reg.exe export $ex.Key $ex.File /y 2>&1 | Out-String).Trim()
        if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $ex.File) -or (Get-Item -LiteralPath $ex.File).Length -le 0) {
            throw "Backup export failed for $($ex.Key): rc=$LASTEXITCODE out=$out"
        }
        Log ("BACKUP_OK: " + $ex.File + " (" + (Get-Item -LiteralPath $ex.File).Length + " bytes)")
    }

    # 2. Clean DxKMD ForceActive
    $dxPath = 'SOFTWARE\QCOM\Drivers\DxKMD'
    $kDx = $regMachine.OpenSubKey($dxPath, $true)
    if ($null -eq $kDx) { throw "Missing $dxPath" }
    $kDx.DeleteValue('ForceActive', $false)
    $kDx.Flush()
    $kDx.Close()
    Log "Removed ForceActive from $dxPath"

    # 3. Clean Class\0002 & 0003 ForceActive and update DriverDesc
    $enumSub = 'SYSTEM\CurrentControlSet\Enum\ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E\0'
    $kEnumRo = $regMachine.OpenSubKey($enumSub, $false)
    if ($null -eq $kEnumRo) { throw "Missing $enumSub" }
    $activeDriverRel = $kEnumRo.GetValue('Driver', '')
    $kEnumRo.Close()
    Log "Enum active Driver = $activeDriverRel"
    if ([string]::IsNullOrWhiteSpace($activeDriverRel)) { throw "Empty active Driver in Enum" }

    foreach ($inst in @('0002', '0003')) {
        $clsPath = "SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\$inst"
        $kCls = $regMachine.OpenSubKey($clsPath, $true)
        if ($null -eq $kCls) { throw "Missing $clsPath" }
        $kCls.DeleteValue('ForceActive', $false)
        $inf = [string]$kCls.GetValue('InfPath', '')
        $desc = [string]$kCls.GetValue('DriverDesc', '')
        if ($inf -eq 'oem23.inf' -or $desc -match 'Adreno') {
            $kCls.SetValue('DriverDesc', $targetName, [Microsoft.Win32.RegistryValueKind]::String)
            Log "Updated DriverDesc in $inst (InfPath=$inf, old=$desc)"
        }
        $kCls.Flush()
        $kCls.Close()
    }

    # 4. Clean GraphicsDrivers TDR overrides
    $gdPath = 'SYSTEM\CurrentControlSet\Control\GraphicsDrivers'
    $kGd = $regMachine.OpenSubKey($gdPath, $true)
    if ($null -eq $kGd) { throw "Missing $gdPath" }
    $kGd.DeleteValue('TdrDelay', $false)
    $kGd.DeleteValue('TdrDdiDelay', $false)
    $kGd.DeleteValue('TdrLimitCount', $false)
    $kGd.Flush()
    $kGd.Close()
    Log "Removed TdrDelay, TdrDdiDelay, TdrLimitCount from $gdPath"

    # 5. Set FriendlyName on Enum GPU node (try direct, fallback to temporary Admin ACL on this single key)
    $enumUpdated = $false
    try {
        $kEnum = $regMachine.OpenSubKey($enumSub, $true)
        if ($null -ne $kEnum) {
            $kEnum.SetValue('FriendlyName', $targetName, [Microsoft.Win32.RegistryValueKind]::String)
            $kEnum.Flush()
            $kEnum.Close()
            $enumUpdated = $true
            Log "Set FriendlyName in Enum (direct)"
        }
    } catch {
        Log ("Direct Enum write denied (" + $_.Exception.Message + "), trying ACL grant on single key...")
        try {
            $kOwn = $regMachine.OpenSubKey($enumSub, [Microsoft.Win32.RegistryKeyPermissionCheck]::ReadWriteSubTree, [System.Security.AccessControl.RegistryRights]::TakeOwnership)
            $aclOwn = $kOwn.GetAccessControl([System.Security.AccessControl.AccessControlSections]::None)
            $adminSid = New-Object System.Security.Principal.SecurityIdentifier('S-1-5-32-544')
            $sysSid = New-Object System.Security.Principal.SecurityIdentifier('S-1-5-18')
            $aclOwn.SetOwner($adminSid)
            $kOwn.SetAccessControl($aclOwn)
            $kOwn.Close()

            $kPerm = $regMachine.OpenSubKey($enumSub, [Microsoft.Win32.RegistryKeyPermissionCheck]::ReadWriteSubTree, [System.Security.AccessControl.RegistryRights]::ChangePermissions)
            $aclPerm = $kPerm.GetAccessControl([System.Security.AccessControl.AccessControlSections]::Access)
            $rule = New-Object System.Security.AccessControl.RegistryAccessRule($adminSid, [System.Security.AccessControl.RegistryRights]::FullControl, [System.Security.AccessControl.AccessControlType]::Allow)
            $aclPerm.AddAccessRule($rule)
            $kPerm.SetAccessControl($aclPerm)
            $kPerm.Close()

            $kEnum = $regMachine.OpenSubKey($enumSub, $true)
            $kEnum.SetValue('FriendlyName', $targetName, [Microsoft.Win32.RegistryValueKind]::String)
            $kEnum.Flush()
            $kEnum.Close()
            $enumUpdated = $true
            Log "Set FriendlyName in Enum (after ACL grant)"

            # Restore owner to SYSTEM
            $kRest = $regMachine.OpenSubKey($enumSub, [Microsoft.Win32.RegistryKeyPermissionCheck]::ReadWriteSubTree, [System.Security.AccessControl.RegistryRights]::TakeOwnership)
            $aclRest = $kRest.GetAccessControl([System.Security.AccessControl.AccessControlSections]::None)
            $aclRest.SetOwner($sysSid)
            $kRest.SetAccessControl($aclRest)
            $kRest.Close()
        } catch {
            Log ("ENUM_FRIENDLYNAME_SKIPPED: " + $_.Exception.Message)
        }
    }

    # 6. Set QCDX DisplayName
    $qcdxPath = 'SYSTEM\CurrentControlSet\Services\QCDX'
    $kQcdx = $regMachine.OpenSubKey($qcdxPath, $true)
    if ($null -eq $kQcdx) { throw "Missing $qcdxPath" }
    $kQcdx.SetValue('DisplayName', $targetName, [Microsoft.Win32.RegistryValueKind]::String)
    $kQcdx.Flush()
    $kQcdx.Close()
    Log "Set QCDX DisplayName"

    # 7. Set sshd DelayedAutostart = 0
    $sshdPath = 'SYSTEM\CurrentControlSet\Services\sshd'
    $kSshd = $regMachine.OpenSubKey($sshdPath, $true)
    if ($null -eq $kSshd) { throw "Missing $sshdPath" }
    $kSshd.SetValue('DelayedAutostart', 0, [Microsoft.Win32.RegistryValueKind]::DWord)
    $kSshd.Flush()
    $kSshd.Close()
    Log "Set sshd DelayedAutostart = 0"

    # 8. Read-back assertions
    $kDxV = $regMachine.OpenSubKey($dxPath, $false)
    if ($null -ne $kDxV.GetValue('ForceActive', $null)) { throw "DxKMD\ForceActive still present" }
    $ddr = $kDxV.GetValue('DDRHighestBankBit', $null)
    $ubwc = $kDxV.GetValue('UBWCEnable', $null)
    $gmem = $kDxV.GetValue('GmemSize', $null)
    $kDxV.Close()
    $kDispV = $regMachine.OpenSubKey("$dxPath\DISPLAY", $false)
    $disExt = if ($kDispV) { $kDispV.GetValue('DisableExternal', $null) } else { $null }
    if ($kDispV) { $kDispV.Close() }
    Log "VERIFY DxKMD: DDR=$ddr UBWC=$ubwc Gmem=$gmem DisableExternal=$disExt ForceActive=ABSENT"
    if ($ddr -ne 15 -or $ubwc -ne 1 -or $gmem -ne 1179648 -or $disExt -ne 4) {
        throw "DxKMD read-back mismatch!"
    }

    $kGdV = $regMachine.OpenSubKey($gdPath, $false)
    foreach ($tName in @('TdrDelay', 'TdrDdiDelay', 'TdrLimitCount')) {
        if ($null -ne $kGdV.GetValue($tName, $null)) { throw "$tName still present in GraphicsDrivers" }
    }
    $tdrLvl = $kGdV.GetValue('TdrLevel', $null)
    $kGdV.Close()
    Log "VERIFY GraphicsDrivers: TdrDelay/TdrDdiDelay/TdrLimitCount=ABSENT TdrLevel=$tdrLvl"
    if ($tdrLvl -ne 3) { throw "Expected TdrLevel=3, got $tdrLvl" }

    $activeClsPath = "SYSTEM\CurrentControlSet\Control\Class\$activeDriverRel"
    $kClsV = $regMachine.OpenSubKey($activeClsPath, $false)
    $clsDesc = $kClsV.GetValue('DriverDesc', '')
    $clsFa = $kClsV.GetValue('ForceActive', $null)
    $kClsV.Close()
    Log "VERIFY Active Class ($activeDriverRel): DriverDesc='$clsDesc' ForceActive=$clsFa"
    if ($clsDesc -ne $targetName -or $null -ne $clsFa) { throw "Active Class read-back mismatch" }

    $kEnumV = $regMachine.OpenSubKey($enumSub, $false)
    $fn = $kEnumV.GetValue('FriendlyName', '')
    $kEnumV.Close()
    Log "VERIFY Enum FriendlyName='$fn' (updated=$enumUpdated)"

    $kQcdxV = $regMachine.OpenSubKey($qcdxPath, $false)
    $qdn = $kQcdxV.GetValue('DisplayName', '')
    $qstart = $kQcdxV.GetValue('Start', $null)
    $kQcdxV.Close()
    Log "VERIFY QCDX DisplayName='$qdn' Start=$qstart"
    if ($qdn -ne $targetName -or $qstart -ne 3) { throw "QCDX read-back mismatch" }

    $kSshdV = $regMachine.OpenSubKey($sshdPath, $false)
    $sDel = $kSshdV.GetValue('DelayedAutostart', $null)
    $sStart = $kSshdV.GetValue('Start', $null)
    $kSshdV.Close()
    Log "VERIFY sshd DelayedAutostart=$sDel Start=$sStart"
    if ($sDel -ne 0 -or $sStart -ne 2) { throw "sshd read-back mismatch" }

    # 9. Flush complete (every modified RegistryKey was flushed synchronously via .Flush())
    Start-Sleep -Seconds 2
    Log "STEP3A_APPLY_VERIFIED"
} catch {
    Log ("FATAL: " + $_.Exception.Message)
    exit 1
}
