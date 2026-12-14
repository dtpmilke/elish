$ErrorActionPreference = 'Stop'
& (Join-Path $PSScriptRoot 'install-offline-touch.ps1')
& (Join-Path $PSScriptRoot 'install-offline-wifi.ps1')
