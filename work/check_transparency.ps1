$p = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Themes\Personalize'
if (Test-Path $p) {
    Get-ItemProperty $p | Select-Object EnableTransparency, SystemUsesLightTheme, AppsUseLightTheme | Format-List | Out-String | Write-Host
}
