$ErrorActionPreference='Continue'
dism.exe /Online /Get-Packages /Format:Table | Select-String -Pattern '5043080|5060842|5132061|ServicingStack|26100\.997' | Select-Object -First 40
