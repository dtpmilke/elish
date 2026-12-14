Get-CimInstance Win32_VideoController | Select-Object Name, VideoProcessor, DriverVersion, Status | Format-List

Write-Host "Active power scheme:"
powercfg /getactivescheme

Write-Host "Display idle timeouts:"
powercfg /query SCHEME_CURRENT SUB_VIDEO VIDEOIDLE
