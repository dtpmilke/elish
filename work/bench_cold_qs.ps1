# bench_cold_qs.ps1
Write-Host "Killing ShellExperienceHost / ShellHost to force cold start..."
Stop-Process -Name "ShellExperienceHost", "StartMenuExperienceHost" -Force -ErrorAction SilentlyContinue

Start-Sleep -Seconds 3

Write-Host "Measuring cold Quick Settings open..."
& "C:\elish\click_quicksettings.ps1"
