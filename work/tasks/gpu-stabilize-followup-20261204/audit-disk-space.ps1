$ErrorActionPreference='Continue'
Write-Host 'DISK_FSUTIL:'
cmd.exe /c 'fsutil volume diskfree c:'
Write-Host 'DISK_WMI:'
Get-CimInstance Win32_LogicalDisk -Filter "DeviceID='C:'" | Format-List DeviceID,Size,FreeSpace
Write-Host 'SYSTEM_FILES:'
Get-ChildItem 'C:\' -Force -File -ErrorAction SilentlyContinue |
  Where-Object { $_.Name -in @('pagefile.sys','hiberfil.sys','swapfile.sys','memory.dmp') } |
  Select-Object FullName,Length,CreationTime,LastWriteTime
Write-Host 'ROOT_LIST:'
cmd.exe /c 'dir /a c:\'
Write-Host 'KNOWN_DIRS:'
foreach($p in @('C:\Windows','C:\Users','C:\ProgramData','C:\Games','C:\Recovery','C:\System Volume Information')) {
  if(Test-Path -LiteralPath $p){
    $sum=(Get-ChildItem -LiteralPath $p -Recurse -File -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum
    '{0,12:N0} MB  {1}' -f ($sum/1MB), $p
  }
}
Write-Host 'VSS:'
vssadmin.exe list shadowstorage
