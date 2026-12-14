$p = Get-Process -Name Speed -ErrorAction Stop
Write-Output ("SPEED_PID={0}" -f $p.Id)
try {
  $p.Modules | Where-Object { $_.ModuleName -match 'd3d9|d3d11|D3D10|qcdx|dgVoodoo' } |
    Select-Object ModuleName,FileName,FileVersion | Format-Table -AutoSize
} catch {
  Write-Output ("MODULE_ENUM_ERROR={0}" -f $_.Exception.Message)
}
