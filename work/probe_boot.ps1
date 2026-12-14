$be = Get-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager' -Name 'BootExecute' -ErrorAction SilentlyContinue
[PSCustomObject]@{
    BootExecute = $be.BootExecute
    VolumeDirty = (fsutil dirty query C:)
} | ConvertTo-Json
